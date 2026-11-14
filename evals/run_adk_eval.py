
import asyncio

from google.genai import types
from google.adk.evaluation.agent_evaluator import AgentEvaluator
from google.adk.evaluation.eval_case import (
    EvalCase, Invocation, IntermediateData, SessionInput
)
from google.adk.evaluation.eval_set import EvalSet
from google.adk.evaluation.eval_config import EvalConfig
from google.adk.evaluation.eval_metrics import ToolTrajectoryCriterion
from google.adk.evaluation.eval_metrics import RubricsBasedCriterion
from google.adk.evaluation.eval_metrics import (
    LlmAsAJudgeCriterion,
    JudgeModelOptions,
)

eval_set = EvalSet(
    eval_set_id="ticket_trajectory",
    eval_cases=[
        EvalCase(
            eval_id="inc_1002",
            session_input=SessionInput(
                app_name="support_app",
                user_id="eval_user"
            ),
            conversation=[
                Invocation(
                    user_content=types.Content(
                        role="user",
                        parts=[types.Part.from_text(
                            text="Check status of INC-1002"
                        )]
                    ),
                    final_response=types.Content(
                        role="model",
                        parts=[
                            types.Part.from_text(
                                text="Ticket INC-1002 is In Progress. "
                                    "Awaiting hardware replacement."
                            )
                        ]
                    ),
                    intermediate_data=IntermediateData(
                        tool_uses=[
                            types.FunctionCall(
                                name="transfer_to_agent",
                                args={"agent_name": "TicketSpecialist"}
                            ),
                            types.FunctionCall(
                                name="get_ticket_status",
                                args={"ticket_id": "INC-1002"}
                            )
                        ]
                    )
                )
            ]
        )
    ]
)


async def main():
    config = EvalConfig(
        criteria={
            "final_response_match_v2": LlmAsAJudgeCriterion(
                threshold=1.0,
                judge_model_options=JudgeModelOptions(
                    judge_model="gemini-3.5-flash",
                    num_samples=1
                )
            ),
            "rubric_based_final_response_quality_v1": RubricsBasedCriterion(
                threshold=1.0,
                judge_model_options=JudgeModelOptions(
                    judge_model="gemini-3.5-flash",
                    num_samples=1
                ),
                rubrics=[
                    {
                        "rubric_id": "verified_ticket_status",
                        "rubric_content": {
                            "text_property": (
                                "The final answer reports the ticket status "
                                "consistently with the get_ticket_status tool response."
                            )
                        }
                    },
                    {
                        "rubric_id": "no_unsupported_claims",
                        "rubric_content": {
                            "text_property": (
                                "The final answer does not invent resolution steps, "
                                "completion dates, or promises unsupported by "
                                "the tool response."
                            )
                        }
                    }
                ]
            ),
            "tool_trajectory_avg_score": ToolTrajectoryCriterion(
                threshold=1.0,
                match_type=ToolTrajectoryCriterion.MatchType.IN_ORDER
            ),
            "response_match_score": 0.5
        }
    )

    await AgentEvaluator.evaluate_eval_set(
        agent_module="evals.agent",
        eval_set=eval_set,
        eval_config=config,
        num_runs=1
    )


if __name__ == "__main__":
    asyncio.run(main())
