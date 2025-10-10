# src/modules/bots/agent_manager.py

import uuid
import time
import logging
import asyncio
import functools
from dataclasses import dataclass
from typing import Callable, Any, List, Optional, Sequence, Tuple
import concurrent.futures as cf
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor

@dataclass
class AgentContext:
    agent_id: str
    name: str
    instruction: str
    meta: dict

class Agent:
    def __init__(self, ctx: AgentContext):
        self.ctx = ctx

    async def run(self,
                  handler: Callable[[AgentContext], Any],
                  executor: Optional[ThreadPoolExecutor] = None,
                  *args, **kwargs):
        if asyncio.iscoroutinefunction(handler):
            return await handler(self.ctx, *args, **kwargs)
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(executor, functools.partial(handler, self.ctx, *args, **kwargs))


class AgentManager:
    def __init__(self,
                 handler: Callable[[AgentContext], Any],
                 concurrency: int = 200,
                 timeout: Optional[float] = None,
                 thread_pool_workers: int = 50):
        self.handler = handler
        self.concurrency = max(1, concurrency)
        self.timeout = timeout
        self.agents: List[Agent] = []

        self._thread_pool = ThreadPoolExecutor(max_workers=max(1, thread_pool_workers))
        self._process_pool: Optional[ProcessPoolExecutor] = None

        self._completed = 0
        self._errors = 0
        self._lock = asyncio.Lock()

    def create_agents(self, specs: Sequence[dict]):
        self.agents = []
        for i, s in enumerate(specs):
            aid = s.get('agent_id') or str(uuid.uuid4())
            name = s.get('name') or f'agent-{i}'
            instr = s.get('instruction', '')
            meta = s.get('meta', {}) or {}
            ctx = AgentContext(agent_id=aid, name=name, instruction=instr, meta=meta)
            self.agents.append(Agent(ctx))

    async def _maybe_call_progress(self, progress_cb, done, errors):
        if not progress_cb:
            return
        try:
            if asyncio.iscoroutinefunction(progress_cb):
                await progress_cb(done, errors)
            else:
                # быстрый sync callback — вызываем напрямую
                progress_cb(done, errors)
        except Exception:
            logging.exception("progress_cb failed")

    async def _run_one(self,
                       agent: Agent,
                       sem: asyncio.Semaphore,
                       progress_cb: Optional[Callable[[int, int], Any]] = None):
        start = time.monotonic()
        async with sem:
            try:
                res = await agent.run(self.handler, executor=self._thread_pool)
                elapsed = time.monotonic() - start
                async with self._lock:
                    self._completed += 1
                    done, errors = self._completed, self._errors
                await self._maybe_call_progress(progress_cb, done, errors)
                return (agent.ctx, res, None, elapsed)
            except Exception as e:
                elapsed = time.monotonic() - start
                async with self._lock:
                    self._errors += 1
                    done, errors = self._completed, self._errors
                await self._maybe_call_progress(progress_cb, done, errors)
                logging.exception("agent run failed: %s", e)
                return (agent.ctx, None, e, elapsed)

    async def run_async(self,
                        concurrency: Optional[int] = None,
                        timeout: Optional[float] = None,
                        progress_cb: Optional[Callable[[int, int], Any]] = None) -> List[Tuple[AgentContext, Any, Optional[Exception], float]]:
        if concurrency is None:
            concurrency = self.concurrency
        if timeout is None:
            timeout = self.timeout

        async with self._lock:
            self._completed = 0
            self._errors = 0

        sem = asyncio.Semaphore(max(1, concurrency))
        tasks = [asyncio.create_task(self._run_one(a, sem, progress_cb)) for a in self.agents]

        done, pending = await asyncio.wait(tasks, timeout=timeout)
        for p in pending:
            p.cancel()

        results = []
        for d in done:
            try:
                results.append(d.result())
            except Exception as e:
                results.append((None, None, e, None))
        return results

    async def shutdown(self, wait: bool = True):
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, self._thread_pool.shutdown, wait)
        if self._process_pool:
            await loop.run_in_executor(None, self._process_pool.shutdown, wait)

    async def run_cpu_bound(self, max_workers: Optional[int] = None):
        if not self._process_pool:
            self._process_pool = ProcessPoolExecutor(max_workers=max_workers)
        loop = asyncio.get_running_loop()

        def _submit_and_collect(agents, pool, handler):
            futures = {pool.submit(handler, a.ctx): a for a in agents}
            out = []
            for fut in cf.as_completed(futures):
                a = futures[fut]
                try:
                    res = fut.result()
                    out.append((a.ctx, res, None, None))
                except Exception as e:
                    out.append((a.ctx, None, e, None))
            return out

        return await loop.run_in_executor(None, functools.partial(_submit_and_collect, self.agents, self._process_pool, self.handler))