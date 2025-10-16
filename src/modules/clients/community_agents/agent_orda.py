# src/modules/clients/community_agents/agent_orda.py

import uuid
import time
import logging
import asyncio
import functools
import concurrent.futures as cf
from dataclasses import dataclass
from typing import Callable, Any, List, Optional, Sequence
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
        *args, **kwargs
    ):
        """handler must be an async function accepting (AgentContext, *args, **kwargs)
        Synchronous handlers are NOT supported anymore.
        """
        if not asyncio.iscoroutinefunction(handler):
            raise RuntimeError("handler must be an async function; synchronous handlers removed")
        return await handler(self.ctx, *args, **kwargs)


class AgentManager:
    def __init__(self,
        handler: Callable[[AgentContext], Any],
        concurrency: int = 30,
        timeout: Optional[float] = None,
        thread_pool_workers: int = 0
    ):
        self.handler = handler
        self.concurrency = max(1, concurrency)
        self.timeout = timeout
        self.agents: List[Agent] = []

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
                loop = asyncio.get_running_loop()
                await loop.run_in_executor(None, lambda: progress_cb(done, errors))
        except Exception:
            logging.exception("progress_cb failed")


    async def _run_one(self,
        agent: Agent,
        sem: asyncio.Semaphore,
        progress_cb: Optional[Callable[[int, int], Any]] = None
    ):
        start = time.monotonic()
        async with sem:
            try:
                res = await agent.run(self.handler)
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
        progress_cb: Optional[Callable[[int, int], Any]] = None
    ):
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
        return