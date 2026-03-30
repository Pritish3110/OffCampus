import { useEffect, useState } from "react";
import { Send, X } from "lucide-react";
import LoadingSpinner from "./LoadingSpinner";

export default function PendingQuestionsModal({ promptGroup, busy, onClose, onSubmit }) {
  const [answers, setAnswers] = useState({});

  useEffect(() => {
    if (!promptGroup) {
      setAnswers({});
      return;
    }

    const nextAnswers = {};
    promptGroup.questions.forEach((question) => {
      nextAnswers[question.id] = question.response || "";
    });
    setAnswers(nextAnswers);
  }, [promptGroup]);

  if (!promptGroup) {
    return null;
  }

  const handleSubmit = (event) => {
    event.preventDefault();
    onSubmit(
      promptGroup.applicationId,
      promptGroup.questions.map((question) => ({
        question_id: question.id,
        response: answers[question.id] || ""
      }))
    );
  };

  return (
    <div className="fixed inset-0 z-[72] flex items-center justify-center bg-black/70 px-4">
      <div className="surface-card w-full max-w-2xl p-6">
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="section-label">Manual input required</p>
            <h2 className="mt-2 text-2xl font-semibold text-primary">{promptGroup.jobTitle}</h2>
            <p className="mt-1 text-sm text-secondary">
              LinkedIn surfaced additional questions. Answer them here and we will resume the application automatically.
            </p>
          </div>
          <button type="button" onClick={onClose} className="button-secondary !p-2">
            <X size={18} />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          {promptGroup.questions.map((question) => (
            <label key={question.id} className="block">
              <span className="mb-2 block text-sm font-medium text-primary">{question.prompt_label}</span>
              <textarea
                rows={question.prompt_type === "textarea" ? 4 : 2}
                value={answers[question.id] || ""}
                onChange={(event) => setAnswers((current) => ({ ...current, [question.id]: event.target.value }))}
                className="input-shell"
                placeholder="Enter your answer"
                required
              />
            </label>
          ))}

          <div className="flex justify-end gap-3 pt-2">
            <button type="button" onClick={onClose} className="button-secondary">
              Later
            </button>
            <button type="submit" disabled={busy} className="button-primary">
              {busy ? <LoadingSpinner label="Submitting..." /> : <><Send size={16} /> Submit answers</>}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
