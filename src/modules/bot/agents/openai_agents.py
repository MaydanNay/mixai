from agents import Agent, InputGuardrail, GuardrailFunctionOutput, Runner
from pydantic import BaseModel
import asyncio

class AIConsultant():
    ru_agent = Agent(
        name="Агент русского языка",
        instructions="Ты должен переводить сообщения на русский язык",
    )

    kz_agent = Agent(
        name="Агент казахского языка",
        handoff_description="",
        instructions="Ты должен переводить сообщения на казахский язык",
    )

    en_agent = Agent(
        name="Агент английского языка",
        handoff_description="",
        instructions="Ты должен переводить сообщения на английский язык",
    )

    AIconsiltant = Agent(
        name="AI-консультант",
        instructions="Ты должен определять язык пользователя и передавать его сообщение соотвествующему агенту",
        handoffs=[ru_agent, kz_agent, en_agent]
    )


class HomeworkOutput(BaseModel):
    is_homework: bool
    reasoning: str

guardrail_agent = Agent(
    name="Проверка ограждения",
    instructions="Проверьте, спрашивает ли пользователь о домашнем задании",
    output_type=HomeworkOutput,
)

math_tutor_agent = Agent(
    name="Репетитор по математике",
    handoff_description="Специалист по математическим вопросам",
    instructions="Вы помогаете решать математические задачи. Объясните свои рассуждения на каждом этапе и приведите примеры",
)

history_tutor_agent = Agent(
    name="Репетитор по истории",
    handoff_description="Специалист по историческим вопросам",
    instructions="Вы оказываете помощь в решении исторических вопросов. Четко объясняете важные события и контекст.",
)


async def homework_guardrail(ctx, agent, input_data):
    result = await Runner.run(guardrail_agent, input_data, context=ctx.context)
    final_output = result.final_output_as(HomeworkOutput)
    return GuardrailFunctionOutput(
        output_info=final_output,
        tripwire_triggered=not final_output.is_homework,
    )

triage_agent = Agent(
    name="Агент по вызову",
    instructions="Вы определяете, какого агента использовать, исходя из вопроса домашнего задания пользователя.",
    handoffs=[history_tutor_agent, math_tutor_agent],
    input_guardrails=[
        InputGuardrail(guardrail_function=homework_guardrail),
    ],
)

async def main():
    result = await Runner.run(triage_agent, "Кто был первым президентом Соединенных Штатов?")
    print(result.final_output)

    result = await Runner.run(triage_agent, "что такое жизнь?")
    print(result.final_output)

if __name__ == "__main__":
    asyncio.run(main())