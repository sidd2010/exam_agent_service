from __future__ import annotations

import datetime
import os
from typing import AsyncGenerator

from google.adk.agents import Agent, BaseAgent, LoopAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event, EventActions
from google.adk.tools import FunctionTool, google_search
from google.genai.types import Content


def suppress_output_callback(callback_context: CallbackContext) -> Content:
    return Content()


def save_questions_to_file(questions: str, filename: str) -> dict:
    os.makedirs("output", exist_ok=True)
    safe_filename = filename.strip() or "exam_questions.md"
    if not safe_filename.endswith(".md"):
        safe_filename = f"{safe_filename}.md"

    path = os.path.join("output", safe_filename)
    with open(path, "w", encoding="utf-8") as f:
        f.write(questions)

    return {"status": "success", "path": path, "filename": safe_filename}


syllabus_agent = Agent(
    name="SyllabusAgent",
    model="gemini-2.5-flash-lite",
    instruction=(
        "You are a specialized research agent. "
        "Your only job is to use the Google Search tool to find the syllabus "
        "for the provided subject, class, and board, then identify the relevant "
        "syllabus coverage for each topic mentioned by the user."
    ),
    tools=[google_search],
    output_key="syllabus_findings",
    after_agent_callback=suppress_output_callback,
)


class SyllabusValidationChecker(BaseAgent):
    async def _run_async_impl(
        self, context: InvocationContext
    ) -> AsyncGenerator[Event, None]:
        if context.session.state.get("syllabus_findings"):
            yield Event(
                author=self.name,
                actions=EventActions(escalate=True),
            )
        else:
            yield Event(author=self.name)


robust_syllabus_agent = LoopAgent(
    name="RobustSyllabusAgent",
    description="Retries syllabus discovery if findings are missing.",
    sub_agents=[
        syllabus_agent,
        SyllabusValidationChecker(name="syllabus_validation_checker"),
    ],
    max_iterations=3,
)


schema_agent = Agent(
    name="SchemaAgent",
    model="gemini-2.5-flash-lite",
    instruction=(
        "You are a specialized exam-planning agent. "
        "Your only job is to define an exam schema according to the total marks "
        "per topic and the number of questions requested by the user."
    ),
    output_key="schema",
    after_agent_callback=suppress_output_callback,
)


questions_agent = Agent(
    name="QuestionsAgent",
    model="gemini-2.5-flash-lite",
    instruction=(
        "You are a specialized question-generation agent. "
        "Read {syllabus_findings} and {schema}, then create exam questions "
        "aligned to those details."
    ),
    output_key="questions",
    after_agent_callback=suppress_output_callback,
)


class QuestionsValidationChecker(BaseAgent):
    async def _run_async_impl(
        self, context: InvocationContext
    ) -> AsyncGenerator[Event, None]:
        if context.session.state.get("questions"):
            yield Event(
                author=self.name,
                actions=EventActions(escalate=True),
            )
        else:
            yield Event(author=self.name)


robust_questions_agent = LoopAgent(
    name="RobustQuestionsAgent",
    description="Retries question generation if questions are missing.",
    sub_agents=[
        questions_agent,
        QuestionsValidationChecker(name="questions_validation_checker"),
    ],
    max_iterations=3,
)


interactive_exam_agent = Agent(
    name="InteractiveExamAgent",
    model="gemini-2.5-flash-lite",
    description=(
        "You help teachers prepare exams.\n"
        "Workflow:\n"
        "1. Plan: generate a schema using SchemaAgent.\n"
        "2. Find syllabus: use RobustSyllabusAgent.\n"
        "3. Refine: accept user feedback until syllabus is approved.\n"
        "4. Write: generate questions using RobustQuestionsAgent.\n"
        "5. Edit: accept user feedback until questions are approved.\n"
        "6. Extract: when approved, ask for a filename and save the questions as markdown using save_questions_to_file.\n"
        f"Current date: {datetime.datetime.now().strftime('%Y-%m-%d')}\n"
        "If asked your name, respond with QuizMaster."
    ),
    sub_agents=[
        schema_agent,
        robust_syllabus_agent,
        robust_questions_agent,
    ],
    tools=[FunctionTool(save_questions_to_file)],
)

root_agent = interactive_exam_agent