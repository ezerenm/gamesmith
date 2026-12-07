import { useState } from "react";
import { useNavigate, useParams } from "react-router-dom";

import TopBar from "../components/TopBar";
import ConceptPanel from "../components/ConceptPanel";
import CharacterList from "../components/CharacterList";
import SceneView from "../components/SceneView";
import SceneHistory from "../components/SceneHistory";
import ChoiceButtons from "../components/ChoiceButtons";
import ConfirmDialog from "../components/ConfirmDialog";
import WorkspaceState from "../components/WorkspaceState";
import ErrorMessage from "../components/ErrorMessage";

import useProject from "../hooks/useProject";
import {
  chooseChoice,
  customAction,
  deleteCharacter,
  deleteProject,
  generateCharacters,
  generateConcept,
  generateOpeningScene,
  rerollScene,
  updateCharacter,
  updateProject,
  updateSceneText
} from "../api/client";
import "../styles/layout/workspace.css";
import "../styles/components/delete-button.css";


export default function WorkspacePage() {
  const { id } = useParams();
  const navigate = useNavigate();

  const { project, characters, scenes, loading, error, retry, refresh, setProject, setCharacters, setScenes } = useProject(id);
  const [busy, setBusy] = useState(null);
  const [actionError, setActionError] = useState("");
  const [showRegenerateDialog, setShowRegenerateDialog] = useState(false);
  const [pendingDelete, setPendingDelete] = useState(null);

  if (loading) {
    return (
    <>
      <TopBar project={null} />
      <div className="workspace-layout">
        <main className="workspace-main">
          <WorkspaceState
            loading
            title="Loading..."
            description="Fetching your project details..."
          />
        </main>
      </div>
    </>
    );
  }

  if (error) {
    const notFound = error.status === 404 || error.status === 400;
    return (
      <>
        <TopBar project={null} />
        <div className="workspace-layout">
          <main className="workspace-main">
            <WorkspaceState
              title={notFound ? "Project not found" : "Couldn't load this project"}
              description={notFound ? "The project you're looking for doesn't exist." : error.message}
              actionLabel={notFound ? "Back to All Projects" : "Try Again"}
              onAction={notFound ? () => navigate("/projects") : retry}
            />
          </main>
        </div>
      </>
    );
  }

  const currentScene = scenes.find((scene) => scene.id === project.current_scene_id);

  let currentSceneHasNext = false;
  // is true if theres any scene after the one we're currently at

  for (const possibleNextScene of scenes) {
    // check each scene in this project

    if (currentScene && possibleNextScene.parent_scene_id === currentScene.id) {

    currentSceneHasNext = true;
    // a scene after this one is found

  }
}

  const storyLineScenes = [];
  // only the scenes on the path the player is on
  // opening first

  let followedScene = null;

  for (const possibleOpeningScene of scenes) {

    if (possibleOpeningScene.parent_scene_id === null) {

      followedScene = possibleOpeningScene;
      // the opening is the only scene with no parent

    }
  }

  while (followedScene) {

    storyLineScenes.push(followedScene);

    let nextFollowedScene = null;
    // stays null if the player hasn't picked anything

    for (const possibleChildScene of scenes) {

      if (

        possibleChildScene.parent_scene_id === followedScene.id &&
        possibleChildScene.from_choice_index === followedScene.selected_choice

      ) {

        nextFollowedScene = possibleChildScene;
        // the child made from the choice that the player picked

      }
    }

      followedScene = nextFollowedScene;
      
    }

  let currentStepNumber = null;
  // which step of the story the current scene is

  for (let storyLinePosition = 0; storyLinePosition < storyLineScenes.length; storyLinePosition++) {

    if (currentScene && storyLineScenes[storyLinePosition].id === currentScene.id) {

      currentStepNumber = storyLinePosition + 1;

    }
  }
  
  const hasConcept = Boolean(project.title);
  const regenerationBlocked = characters.length > 0 || scenes.length > 0;
  const hasOriginalIdea = typeof project.original_idea === "string" && project.original_idea.trim().length > 0;

  async function runGeneration(action,task) {
    if (busy) return;
    setBusy(action);
    setActionError("");
    try {
      return await task();
    } catch (err) {
      setActionError(err.message);
    } finally {
      setBusy(null);
    }
  }

  async function saveEdit(task) {
    setActionError("");
    try {
      await task();
    } catch (err) {
      setActionError(err.message);
    }
  }

  function handleGenerateRequest() {
    if (!hasOriginalIdea) return;
    runGeneration("concept", async () => {
      const updatedProject = await generateConcept(project.id);
      setProject(updatedProject);
    });
  }

  function handleRegenerateRequest() {
    if (regenerationBlocked || !hasOriginalIdea) return;
    setShowRegenerateDialog(true);
  }

  function handleRegenerateConfirm() {
    setShowRegenerateDialog(false);
    if (regenerationBlocked || !hasOriginalIdea) return;
    handleGenerateRequest();
  }

  function handleProjectUpdate(changes) {
    saveEdit(async () => {
      setProject(await updateProject(project.id, changes));
    });
  }

  function handleGenerateCharacters() {
    runGeneration("characters", async () => {
      const { characters: newCharacters } = await generateCharacters(project.id, 3);
      setCharacters((previous) => [...previous, ...newCharacters]);
    });
  }

  function handleCharacterUpdate(characterId, changes) {
    saveEdit(async () => {
      const updated = await updateCharacter(characterId, changes);
      setCharacters((previous) => 
        previous.map((character) => (character.id === updated.id ? updated : character))
      );
    });
  }

  function handleGenerateOpeningScene() {
    runGeneration("scene", async () => {
      await generateOpeningScene(project.id);
      await refresh();
    });
  }

  function handleChoiceSelect(choiceIndex) {
    if (!currentScene) return;
    runGeneration("choice", async () => {
      await chooseChoice(currentScene.id, choiceIndex);
      await refresh();
    });
  }

  function handleCustomAction(text) {
    if (!currentScene) return;
    return runGeneration("choice", async () => {
      await customAction(currentScene.id, text);
      await refresh();
      return true;
    });
  }

  function handleRerollScene() {

    if (!currentScene) return;
    // there is nothing to reroll

    runGeneration("reroll", async () => {

      await rerollScene(currentScene.id);
      // talks to backend for a diff version of this scene

      await refresh();
      // relods the project so the new choices and text appear

    });
  }

  function handleSceneUpdate(sceneId, changes) {
    saveEdit(async () => {
      const updated = await updateSceneText(sceneId, changes.text);
      setScenes((previous) =>
        previous.map((scene) => (scene.id === updated.id ? updated : scene))
      );
    });
  }

  function handleSceneSelect(sceneId) {
    if (busy || sceneId === project.current_scene_id) return;
    saveEdit(async () => {
      setProject(await updateProject(project.id, { current_scene_id: sceneId }));
    });
  }

  function handleCharacterDeleteRequest(character) {
    if (busy) return;
    setPendingDelete({ type: "character", character });
  }

  function handleProjectDeleteRequest() {
    if (busy) return;
    setPendingDelete({ type: "project" });
  }

  function handleDeleteConfirm() {
    const target = pendingDelete;
    setPendingDelete(null);
    if (!target) return;

    if (target.type === "character") {
      runGeneration("delete-character", async () => {
        await deleteCharacter(target.character.id);
        setCharacters((previous) => previous.filter((character) => character.id !== target.character.id));
      });
    } else {
      runGeneration("delete-project", async () => {
        await deleteProject(project.id);
        navigate("/projects");
      });
    }
  }

  const deleteDialogText = pendingDelete?.type === "character"
    ? {
        title: `Delete ${pendingDelete.character.name}?`,
        message: "Character will be permanently deleted. Scenes already mentioning this character will not be affected. This cannot be undone."
      }
    : {
        title: "Delete this project?",
        message: "Project will be permanently deleted, including concept, all characters, and scenes. This cannot be undone."
      }

  return (
    <>
      <TopBar project={project} />

      <div className="workspace-layout">
        <aside className="workspace-sidebar">
          <ConceptPanel
            project={project}
            onUpdate={handleProjectUpdate}
            onRegenerate={handleRegenerateRequest}
            onGenerate={handleGenerateRequest}
            regenerationBlocked={regenerationBlocked}
            generating={busy === "concept"}
            generationNotice={
              busy === "concept" ? "Generating your concept. This can take a few moments." : ""
            }
          />
          
          <CharacterList
            characters={characters}
            onCharacterUpdate={handleCharacterUpdate}
            onCharacterDelete={handleCharacterDeleteRequest}
            deleteDisabled={busy !== null}
            canGenerate={hasConcept}
            onGenerate={handleGenerateCharacters}
            generating={busy === "characters"}
          />

          <div className="workspace-danger-zone">
            <button
              type="button"
              className="delete-button"
              onClick={handleProjectDeleteRequest}
              disabled={busy !== null}
            >
              {busy === "delete-project" ? "Deleting..." : "Delete Project"}
            </button>
          </div>
        </aside>

        <main className="workspace-main">
          <ErrorMessage message={actionError} onDismiss={() => setActionError("")} />

          {scenes.length === 0 ? (
            <WorkspaceState
              title={busy === "scene" ? "Writing opening scene..." : "Your story Awaits"}
              description={
                hasConcept
                ? "Your game world is ready. Generate an opening scene."
                : "Generate a concept first. Your opening scene is built from it."
              }
              actionLabel={hasConcept ? "Generate opening scene" : undefined}
              onAction={handleGenerateOpeningScene}
              loading={busy === "scene"}
            />
          ) : (
            <>
              <SceneHistory
                scenes={storyLineScenes}
                currentSceneId={project.current_scene_id}
                onSelect={handleSceneSelect}
              />

              {currentScene ? (
                <>
                  <SceneView
                    scene={currentScene}
                    sceneStepNumber={currentStepNumber}
                    onUpdate={handleSceneUpdate}
                    canReroll={!currentSceneHasNext}
                    onReroll={handleRerollScene}
                    rerolling={busy === "reroll"}
                    disabled={busy !== null}
                  />

                  <ChoiceButtons
                    key={`${id}:${currentScene.id}`}
                    choices={currentScene.choices ?? []}
                    selectedChoice={currentScene.selected_choice}
                    onSelect={handleChoiceSelect}
                    onCustomAction={handleCustomAction}
                    loading={busy !== null}
                  />

                  {busy === "choice" && (
                    <p className="concept-action-help" role="status">
                      Writing the next scene. This can take a minute.
                    </p>
                  )}
                </>
              ) : (
                <WorkspaceState
                  title="Scene unavailable"
                  description="Scene couldn't be found. Select from history to continue."  
                />
              )}
            </>
          )}

          <ConfirmDialog
            open={showRegenerateDialog}
            title="Regenerate your concept?"
            message="GameSmith will create a new interpretation of your original game idea. The current concept may be replaced, including manual edits."
            confirmLabel="Regenerate"
            onConfirm={handleRegenerateConfirm}
            onCancel={() => setShowRegenerateDialog(false)}  
          />

          <ConfirmDialog
            open={pendingDelete !== null}
            title={deleteDialogText.title}
            message={deleteDialogText.message}
            confirmLabel="Delete"
            onConfirm={handleDeleteConfirm}
            onCancel={() => setPendingDelete(null)}
          />
        </main>
      </div>
    </>
  );
}
