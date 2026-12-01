import "../styles/components/error-message.css";

// Shows a backend error message (client.js errors are already user-friendly).
// Renders nothing when there's no message.
export default function ErrorMessage({ message, onDismiss }) {
  if (!message) return null;

  return (
    <div className="error-message" role="alert">
      <p>{message}</p>
      {typeof onDismiss === "function" && (
        <button
          type="button"
          className="error-message-dismiss"
          onClick={onDismiss}
          aria-label="Dismiss error"
        >
          ×
        </button>
      )}
    </div>
  );
}