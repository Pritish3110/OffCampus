import { useState } from "react";
import { submitPendingAnswers } from "../api/client";

function groupQuestionsByApplication(questions) {
  return questions.reduce((groups, question) => {
    if (!groups[question.application_id]) {
      groups[question.application_id] = [];
    }
    groups[question.application_id].push(question);
    return groups;
  }, {});
}

export default function PendingQuestionsPanel({ questions, onSubmitted, pushToast }) {
  const [answers, setAnswers] = useState({});
  const [submittingId, setSubmittingId] = useState(null);

  if (!questions.length) {
    return null;
  }

  const groupedQuestions = groupQuestionsByApplication(questions);

  const handleSubmit = async (applicationId) => {
    const applicationQuestions = groupedQuestions[applicationId] || [];
    const payload = applicationQuestions
      .filter((question) => answers[question.id]?.trim())
      .map((question) => ({
        question_id: question.id,
        response: answers[question.id].trim()
      }));

    if (payload.length !== applicationQuestions.length) {
      pushToast("Answer every pending question before resuming automation.", "ERROR");
      return;
    }

    setSubmittingId(applicationId);
    try {
      const response = await submitPendingAnswers(applicationId, payload);
      pushToast(response.message || "Application resume task started.", "INFO");
      setAnswers((current) => {
        const next = { ...current };
        applicationQuestions.forEach((question) => {
          delete next[question.id];
        });
        return next;
      });
      await onSubmitted();
    } catch (error) {
      pushToast(error.response?.data?.detail || "Unable to resume application.", "ERROR");
    } finally {
      setSubmittingId(null);
    }
  };

  return (
    <section className="surface-card p-5">
      <div className="flex items-center justify-between gap-3">
        <div>
          <p className="section-kicker">Application Questions</p>
          <h2 className="section-title mt-2">Resume interrupted applications</h2>
        </div>
        <span className="tag-pill">{questions.length} pending</span>
      </div>

      <div className="mt-5 space-y-4">
        {Object.entries(groupedQuestions).map(([applicationId, applicationQuestions]) => (
          <div key={applicationId} className="panel-muted rounded-2xl p-4">
            <div className="flex items-center justify-between gap-3">
              <div>
                <p className="text-sm font-semibold">Application #{applicationId}</p>
                <p className="mt-1 body-copy">Answer the missing fields, then continue automation.</p>
              </div>
              <button
                type="button"
                onClick={() => handleSubmit(Number(applicationId))}
                disabled={submittingId === Number(applicationId)}
                className="button-primary"
              >
                {submittingId === Number(applicationId) ? "Resuming..." : "Resume automation"}
              </button>
            </div>

            <div className="mt-4 grid gap-4 md:grid-cols-2">
              {applicationQuestions.map((question) => (
                <label key={question.id} className="block">
                  <span className="field-label">{question.prompt_label}</span>
                  <input
                    value={answers[question.id] || ""}
                    onChange={(event) =>
                      setAnswers((current) => ({
                        ...current,
                        [question.id]: event.target.value
                      }))
                    }
                    className="input-shell"
                    placeholder="Type your answer"
                  />
                </label>
              ))}
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
