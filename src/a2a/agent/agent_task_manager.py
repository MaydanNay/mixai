import json
import logging
from typing import Union, AsyncIterable

import src.a2a.server.utils as utils
from src.a2a.types import (
    DataPart,
    SendTaskRequest,
    TaskSendParams,
    Message,
    TaskStatus,
    Artifact,
    TaskStatusUpdateEvent,
    TaskArtifactUpdateEvent,
    TextPart,
    TaskState,
    Task,
    SendTaskResponse,
    InternalError,
    JSONRPCResponse,
    SendTaskStreamingRequest,
    SendTaskStreamingResponse,
)
from src.a2a.server import InMemoryTaskManager

logger = logging.getLogger(__name__)


class AgentTaskManager(InMemoryTaskManager):
    def __init__(self, agent):
        super().__init__()
        self.agent = agent

    def _validate_request(self,
        request: Union[SendTaskRequest, SendTaskStreamingRequest]
    ) -> JSONRPCResponse | None:
        params: TaskSendParams = request.params
        # Проверяем поддержку выходных форматов
        if params.acceptedOutputModes:
            if not utils.are_modalities_compatible(
                params.acceptedOutputModes,
                self.agent.SUPPORTED_CONTENT_TYPES
            ):
                return utils.new_incompatible_types_error(request.id)
        return None

    async def on_send_task(self, request: SendTaskRequest) -> SendTaskResponse:
        # Валидация
        error = self._validate_request(request)
        if error:
            return error

        # Инициализация задачи
        await self.upsert_task(request.params)
        return await self._invoke(request)

    async def update_store(
        self, task_id: str, status: TaskStatus, artifacts: list[Artifact]
    ) -> Task:
        async with self.lock:
            try:
                task = self.tasks[task_id]
            except KeyError:
                logger.error(f"Задача {task_id} не найдена для обновления задания")
                raise ValueError(f"Задача {task_id} не найдена")
            task.status = status
            
            if artifacts is not None:
                if task.artifacts is None:
                    task.artifacts = []
                task.artifacts.extend(artifacts)
            return task
        
    async def _invoke(self, request: SendTaskRequest) -> SendTaskResponse:
        params: TaskSendParams = request.params
        query = self._get_user_query(params)
        try:
            result_text = await self.agent.invoke(query, params.sessionId)
        except Exception as e:
            # Возвращаем JSONRPC-ошибку
            return SendTaskResponse(
                id=request.id,
                error=InternalError(message=str(e))
            )

        # Создаем текстовую часть
        part = TextPart(text=result_text)
        status = TaskStatus(
            state=(TaskState.INPUT_REQUIRED if "MISSING_INFO:" in result_text else TaskState.COMPLETED),
            message=Message(role="agent", parts=[part])
        )

        # Сохраняем финальный статус
        task = await self.update_store(
            params.id,
            status,
            []
        )
        return SendTaskResponse(id=request.id, result=task)
    
    def _get_user_query(self, params: TaskSendParams) -> str:
        parts = params.message.parts
        if not parts:
            raise ValueError("Message.parts пуст")

        query_parts = []
        for part in parts:
            if isinstance(part, TextPart):
                query_parts.append(part.text)
            elif isinstance(part, DataPart):
                data_str = json.dumps(part.data)
                query_parts.append(f"[DATA: {data_str}]")
            else:
                raise ValueError(f"Неподдерживаемый тип детали: {type(part)}")

        return " ".join(query_parts)

    async def _stream_generator(
        self, request: SendTaskStreamingRequest
    ) -> AsyncIterable[SendTaskStreamingResponse]:
        params = request.params
        task_id = params.id
        query = self._get_user_query(params)

        try:
            # Генерируем ответы от бизнес-логики
            async for item in self.agent.stream(query, params.sessionId):
                # Промежуточный ответ
                if not item.get("is_task_complete", False):
                    part = TextPart(text=item.get("updates", ""))
                    status = TaskStatus(
                        state=TaskState.WORKING,
                        message=Message(role="agent", parts=[part])
                    )
                    await self.update_store(task_id, status, [])
                    yield SendTaskStreamingResponse(
                        id=request.id,
                        result=TaskStatusUpdateEvent(
                            id=task_id,
                            status=status,
                            final=False
                        )
                    )
                    continue

                # Финальный ответ
                content = item.get("content")
                if isinstance(content, str):
                    part = TextPart(text=content)
                    status = TaskStatus(
                        state=TaskState.COMPLETED,
                        message=Message(role="agent", parts=[part])
                    )
                    await self.update_store(task_id, status, [])
                    yield SendTaskStreamingResponse(
                        id=request.id,
                        result=TaskStatusUpdateEvent(
                            id=task_id,
                            status=status,
                            final=True
                        )
                    )
                    return
                
                # Если вернулся не-текст (DataPart)
                data_str = json.dumps(content)
                part = TextPart(text=data_str)
                artifact = Artifact(parts=[part])
                status = TaskStatus(
                    state=TaskState.COMPLETED,
                    message=Message(role="agent", parts=[part])
                )
                # Сохраняем артефакт и статус
                await self.update_store(task_id, status, [artifact])
                yield SendTaskStreamingResponse(
                    id=request.id,
                    result=TaskArtifactUpdateEvent(
                        id=task_id,
                        artifact=artifact
                    )
                )
                yield SendTaskStreamingResponse(
                    id=request.id,
                    result=TaskStatusUpdateEvent(
                        id=task_id,
                        status=status,
                        final=True
                    )
                )
                return
        except Exception as e:
            logger.error(f"Ошибка в генераторе потоков: {e}")
            yield SendTaskStreamingResponse(
                id=request.id,
                error=InternalError(message=str(e))
            )

    # async def on_send_task_subscribe(
    #     self, request: SendTaskStreamingRequest
    # ) -> AsyncIterable[SendTaskStreamingResponse] | JSONRPCResponse:
    #     error = self._validate_request(request)
    #     if error:
    #         return error
    #     # Инициализируем задачу
    #     await self.upsert_task(request.params)
    #     # Возвращаем SSE-генератор
    #     async for ev in self._stream_generator(request):
    #         yield ev

    async def on_send_task_subscribe(
        self, request: SendTaskStreamingRequest
    ) -> AsyncIterable[SendTaskStreamingResponse] | JSONRPCResponse:
        error = self._validate_request(request)
        if error:
            return error

        # Возврат асинхронного генератора, без `yield` в этой функции
        return self._stream_generator(request)
