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

    # async def on_send_task(self, request: SendTaskRequest) -> SendTaskResponse:
    #     logger.info(f"on_send_task: {request}")
    #     error = self._validate_request(request)
    #     if error:
    #         logger.info(f"on_send_task error: {error}")
    #         return error

    #     # Инициализация задачи
    #     update_task = await self.upsert_task(request.params)
    #     logger.info(f"update_task: {update_task}")
    #     return await self._invoke(request)
    
    async def on_send_task(self, request: SendTaskRequest) -> SendTaskResponse:
        logger.info(f"[on_send_task] request.id={request.id}, sessionId={request.params.sessionId}")

        # Валидация
        error = self._validate_request(request)
        if error:
            logger.warning(f"[on_send_task] validation failed: {error}")
            return error

        # Upsert задачи и логирование её реального ID
        update_task = await self.upsert_task(request.params)
        # В объекте Task поле называется `id`, а не `task_id`
        logger.info(f"[on_send_task] upsert_task done - task.id={update_task.id}, state={update_task.status.state}")

        # Передаём выполнение внутрь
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
        
    # async def _invoke(self, request: SendTaskRequest) -> SendTaskResponse:
    #     params: TaskSendParams = request.params
    #     query = self._get_user_query(params)
    #     try:
    #         result_text = await self.agent.invoke(query, params.sessionId)

    #     except Exception as e:
    #         # Возвращаем JSONRPC-ошибку
    #         return SendTaskResponse(
    #             id=request.id,
    #             error=InternalError(message=str(e))
    #         )

    #     # Создаем текстовую часть
    #     part = TextPart(text=result_text)
    #     status = TaskStatus(
    #         state=(TaskState.INPUT_REQUIRED if "MISSING_INFO:" in result_text else TaskState.COMPLETED),
    #         message=Message(role="agent", parts=[part])
    #     )

    #     # Сохраняем финальный статус
    #     task = await self.update_store(
    #         params.id,
    #         status,
    #         []
    #     )
    #     return SendTaskResponse(id=request.id, result=task)
    

    async def _invoke(self, request: SendTaskRequest) -> SendTaskResponse:
        params = request.params
        query = self._get_user_query(params)
        logger.info(f"[ _invoke ] task.id={params.id}, user_query={query!r}")

        # Вызов консультанта
        try:
            result_text = await self.agent.invoke(query, params.sessionId)
        except Exception as e:
            logger.exception(f"[ _invoke ] agent.invoke error")
            return SendTaskResponse(
                id=request.id,
                error=InternalError(message=str(e))
            )
        logger.info(f"[ _invoke ] agent.invoke returned={result_text!r}")

        # Формируем TaskStatus
        part = TextPart(text=result_text)
        status = TaskStatus(
            state=(TaskState.INPUT_REQUIRED if "MISSING_INFO:" in result_text else TaskState.COMPLETED),
            message=Message(role="agent", parts=[part])
        )
        logger.info(f"[ _invoke ] built TaskStatus - state={status.state}")

        # Сохраняем в store
        task = await self.update_store(params.id, status, [])
        # Опять же - поле `id`, не `task_id`
        logger.info(f"[ _invoke ] update_store done - task.id={task.id}, artifacts={task.artifacts}")

        # Возвращаем готовый JSON-RPC ответ
        logger.info(f"[ _invoke ] returning SendTaskResponse id={request.id}")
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
        pass

    async def on_send_task_subscribe(
        self, request: SendTaskStreamingRequest
    ) -> AsyncIterable[SendTaskStreamingResponse] | JSONRPCResponse:
        pass