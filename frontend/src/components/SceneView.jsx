import EditableText from "./EditableText";
import "../styles/components/scene-view.css";

export default function SceneView({ scene, sceneStepNumber, onUpdate, canReroll = false, onReroll, rerolling = false, disabled = false }) {
  if (!scene) {
    return (
      <article className="parchment-panel scene-view">
        <div className="scene-empty">
          <h2>No Scene Yet</h2>
          <p>Generate an opening scene to begin your story.</p>
        </div>
      </article>
    );
  }

  return (
    <article className="parchment-panel scene-view">
      <div className="scene-heading">
        <span className="scene-label">CURRENT SCENE</span>
        <span className="scene-number">SCENE {sceneStepNumber ?? scene.id}</span>
      </div>

      <div className="scene-content">
        <h2 className="scene-title">
          {typeof scene.title === "string" && scene.title.trim()
            ? scene.title.trim()
            : `Scene ${sceneStepNumber ?? scene.id}`}
        </h2>

        <div className="scene-text">
          <EditableText
            value={scene.text}
            multiline
            label="Edit scene narrative"
            onSave={(value) => onUpdate?.(scene.id, { text: value })}
          />
        </div>

        {canReroll && typeof onReroll === "function" && (
          <div className="scene-reroll">
            {/* only shows on the newest scene of a path ever */}

            <button
              type="button"
              className="scene-reroll-button"
              onClick={onReroll}
              disabled={disabled}
            >
              {rerolling ? "Rewriting scene..." : "↻ Reroll this scene"}
            </button>
            {/* text will change while google gemini is running */}
          </div>
        )}
      </div>
    </article>
  );
}
