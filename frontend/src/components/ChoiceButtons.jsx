import { useId, useRef, useState } from "react";
import "../styles/components/choice-buttons.css";

const CUSTOM_ACTION_LIMIT = 200;

export default function ChoiceButtons({
  choices = [],
  selectedChoice = null,
  onSelect,
  onCustomAction,
  loading = false
}) {
  const [draft, setDraft] = useState("");
  const submitting = useRef(false);
  const fieldId = useId();
  const countId = `${fieldId}-count`;
  const text = draft.trim();
  // Count Unicode code points, matching Python's len() for the submitted text.
  const count = Array.from(text).length;
  const overLimit = count > CUSTOM_ACTION_LIMIT;
  const canSubmit = count > 0 && !overLimit && !loading;

  async function handleSubmit(event) {
    event.preventDefault();
    if (!canSubmit || submitting.current) return;

    submitting.current = true;
    try {
      if (await onCustomAction(text)) setDraft("");
    } finally {
      submitting.current = false;
    }
  }

  function handleKeyDown(event) {
    if (
      event.key !== "Enter"
      || !(event.ctrlKey || event.metaKey)
      || event.shiftKey
      || event.altKey
      || event.nativeEvent.isComposing
    ) return;

    event.preventDefault();
    if (canSubmit && !event.repeat) event.currentTarget.form.requestSubmit();
  }

  return (
    <section className="choice-section">
      <h3 className="choice-heading">WHAT HAPPENS NEXT?</h3>

      <div className="choice-list">
        {choices.map((choice) => (
          <button
            key={choice.index}
            type="button"
            className={`choice-button ${
              selectedChoice === choice.index ? "selected" : ""
            }`}
            onClick={() => onSelect?.(choice.index)}
            disabled={loading}
            aria-pressed={selectedChoice === choice.index}
          >
            <span className="choice-index">
              {String(choice.index + 1).padStart(2, "0")}
            </span>

            <span className="choice-text">{choice.text}</span>

            <span className="choice-arrow">→</span>
          </button>
        ))}
      </div>

      <div className="custom-path-divider" aria-hidden="true">OR</div>
      <form className="custom-path-form" onSubmit={handleSubmit}>
        <label className="custom-path-label" htmlFor={fieldId}>Write your own path</label>
        <div className="custom-path-composer">
          <textarea
            id={fieldId}
            rows={3}
            maxLength={CUSTOM_ACTION_LIMIT}
            placeholder="Describe what should happen next..."
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={handleKeyDown}
            readOnly={loading}
            aria-invalid={overLimit}
            aria-describedby={countId}
          />
          <div className="custom-path-toolbar">
            <span id={countId} className="custom-path-count">{count} / {CUSTOM_ACTION_LIMIT}</span>
            <button
              type="submit"
              className="custom-path-submit"
              disabled={!canSubmit}
              aria-label="Generate the next scene"
              aria-keyshortcuts="Control+Enter Meta+Enter"
            >
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M12 19V5m-6 6 6-6 6 6" />
              </svg>
            </button>
          </div>
        </div>
      </form>
    </section>
  );
}
