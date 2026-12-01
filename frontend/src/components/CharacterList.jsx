import WorkspaceState from "./WorkspaceState";
import CharacterCard from "./CharacterCard";
import "../styles/components/characters.css";

export default function CharacterList({
  characters = [],
  onCharacterUpdate,
  onCharacterDelete,
  deleteDisabled = false,
  canGenerate = false,
  onGenerate,
  generating = false
}) {
  const showGenerate = canGenerate && typeof onGenerate === "function";

  return (
    <section className="character-list">
      <div className="character-list-heading">
        <span className="panel-label">CHARACTERS</span>
        <span className="character-count">{characters.length}</span>
      </div>

      {characters.length === 0 ? (
        <WorkspaceState
          title={generating ? "Generating characters..." : "No characters yet"}
          description={
            canGenerate
              ? "Generate characters to begin populating your game world."
              : "Generate a concept first. Characters are built to fit it."
          }
          actionLabel={showGenerate ? "Generate Characters" : undefined}
          onAction={onGenerate}
          loading={generating}
        />
      ) : (
        <>
          <div className="character-cards">
            {characters.map((character) => (
              <CharacterCard
                key={character.id}
                character={character}
                onUpdate={onCharacterUpdate}
                onDelete={onCharacterDelete}
                deleteDisabled={deleteDisabled}
              />
            ))}
          </div>

          {showGenerate && (
            <button
              type="button"
              className="concept-regenerate-button character-generate-more"
              onClick={onGenerate}
              disabled={generating}
            >
              {generating ? "Creating characters..." : "+ Generate More Characters"}
            </button>
          )}
        </>
      )}
    </section>
  );
}
