"""Milestone 1 contract checks against isolated on-disk SQLite databases."""

from datetime import datetime
import os
from pathlib import Path
import subprocess
import sys

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import URL, create_engine, event, text
from sqlalchemy.orm import sessionmaker

from backend import crud, database, main

from backend.errors import ApiError

from backend.routers import projects as projectsRouter
from backend.routers import scenes as scenesRouter


@pytest.fixture
def isolatedApp(tmp_path, monkeypatch):
    testEngine = create_engine(
        URL.create("sqlite", database=str(tmp_path / "projects.db")),
        connect_args={"check_same_thread": False},
    )
    event.listen(testEngine, "connect", database.enableForeignKeys)
    monkeypatch.setattr(database, "engine", testEngine)
    monkeypatch.setattr(main, "engine", testEngine)
    monkeypatch.setattr(database, "sessionFactory", sessionmaker(bind=testEngine))
    yield main.app
    testEngine.dispose()


@pytest.fixture
def client(isolatedApp):
    with TestClient(isolatedApp) as testClient:
        yield testClient


def testProjectLifecycle(client):
    assert client.get("/projects").json() == {"projects": []}
    originalIdea = "  Magic costs memories.\nWho pays?  "
    response = client.post("/projects", json={"original_idea": originalIdea})
    assert response.status_code == 201
    project = response.json()
    assert set(project) == {
        "id", "original_idea", "title", "premise", "genre", "tone", "setting",
        "current_scene_id", "created_at", "updated_at",
    }
    assert project["original_idea"] == originalIdea
    for field in ("title", "premise", "genre", "tone", "setting", "current_scene_id"):
        assert project[field] is None
    assert project["created_at"] == project["updated_at"]
    assert datetime.fromisoformat(project["created_at"]).utcoffset().total_seconds() == 0
    assert client.get("/projects").json() == {"projects": [project]}
    assert client.get(f"/projects/{project['id']}").json() == {
        "project": project, "characters": [], "scenes": [],
    }


@pytest.mark.parametrize("body", [
    {}, {"original_idea": ""}, {"original_idea": " \n\t "},
    {"original_idea": None}, {"original_idea": 123},
    {"original_idea": []}, {"original_idea": {}}, [], None,
    {"original_idea": "Idea", "title": "Must not be accepted"},
])
def testInvalidBodies(client, body):
    response = client.post("/projects", json=body)
    assert response.status_code == 400
    assert response.json() == {"error": "invalid_input", "message": "Please enter a game idea."}
    assert client.get("/projects").json() == {"projects": []}


@pytest.mark.parametrize("body", ["", "{", '{"original_idea":'])
def testMalformedJson(client, body):
    response = client.post("/projects", content=body, headers={"Content-Type": "application/json"})
    assert response.status_code == 400
    assert response.json()["error"] == "invalid_input"


def testMissingProject(client):
    response = client.get("/projects/999999")
    assert response.status_code == 404
    assert response.json() == {"error": "not_found", "message": "Project not found."}


@pytest.mark.parametrize("projectId", ["abc", "0", "-1"])
def testInvalidId(client, projectId):
    response = client.get(f"/projects/{projectId}")
    assert response.status_code == 400
    assert response.json()["error"] == "invalid_input"


def testHealthDocsAndCors(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/docs").status_code == 200
    schema = client.get("/openapi.json").json()
    postResponses = schema["paths"]["/projects"]["post"]["responses"]
    assert "201" in postResponses and "400" in postResponses and "422" not in postResponses
    for origin in ("http://localhost:5173", "http://127.0.0.1:5173"):
        response = client.options("/projects", headers={
            "Origin": origin, "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        })
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == origin
    response = client.get("/health", headers={"Origin": "https://unapproved.example"})
    assert "access-control-allow-origin" not in response.headers


def testForeignKeysEnabled(client):
    with database.engine.connect() as connection:
        assert connection.execute(text("PRAGMA foreign_keys")).scalar() == 1


def testServerErrorsAreSafe(client, monkeypatch):
    def fail(session):
        raise RuntimeError("Private database details")

    monkeypatch.setattr(crud, "listProjects", fail)
    with TestClient(main.app, raise_server_exceptions=False) as safeClient:
        response = safeClient.get("/projects")
    assert response.status_code == 500
    assert response.json() == {
        "error": "internal_error", "message": "Something went wrong. Please try again.",
    }


def testNoGeminiCalls(client, monkeypatch):
    from google import genai

    def fail(*args, **kwargs):
        pytest.fail("Project CRUD must not construct a Gemini client")

    monkeypatch.setattr(genai, "Client", fail)
    assert client.post("/projects", json={"original_idea": "No AI needed"}).status_code == 201


def testPersistenceAcrossProcesses(tmp_path):
    repoRoot = Path(__file__).resolve().parents[2]
    environment = {**os.environ, "GAMESMITH_DB_PATH": str(tmp_path / "persistent.db")}
    createCode = '''
from fastapi.testclient import TestClient
from backend.main import app
with TestClient(app) as client:
    response = client.post('/projects', json={'original_idea': 'Saved across restarts'})
    assert response.status_code == 201
    assert response.json()['id'] == 1
'''
    reopenCode = '''
from fastapi.testclient import TestClient
from backend.main import app
with TestClient(app) as client:
    data = client.get('/projects/1').json()
    assert data['project']['original_idea'] == 'Saved across restarts'
    assert data['characters'] == [] and data['scenes'] == []
'''
    for code in (createCode, reopenCode):
        subprocess.run([sys.executable, "-c", code], cwd=repoRoot, env=environment, check=True)

def fakeSceneGenerator(promptText, outputSchema, requiredFieldNames):

    if "characters" in requiredFieldNames:

        return {"characters": [{"name": "Korra Vain", "role": "rival captain", "traits": ["bold"], "backstory": "A test backstory."}]}
    

    if "title" in requiredFieldNames:

        return {

            "title": "Test Game", "premise": "A test premise.", "genre": "adventure",
            "tone": "hopeful", "setting": "A test harbor.",

        }
    
    return {"text": "The harbor bell rings.", "choices": ["Board the ship", "Follow the stranger"]}

def testOpeningSceneNeedsConcept(client, monkeypatch):

    monkeypatch.setattr(projectsRouter, "generateJson", fakeSceneGenerator)

    noConceptProjectId = client.post("/projects", json={"original_idea": "Pirates"}).json()["id"]

    noConceptResponse = client.post(f"/projects/{noConceptProjectId}/scenes", json={})

    assert noConceptResponse.status_code == 409

    assert noConceptResponse.json()["error"] == "concept_required"

def testOpeningSceneisSavedOnce(client, monkeypatch):

    monkeypatch.setattr(projectsRouter, "generateJson", fakeSceneGenerator)

    sceneTestProjectId = client.post("/projects", json={"original_idea": "Pirates"}).json()["id"]

    client.post(f"/projects/{sceneTestProjectId}/concept", json={})

    firstSceneResponse = client.post(f"/projects/{sceneTestProjectId}/scenes", json={})

    assert firstSceneResponse.status_code == 200

    openingScene = firstSceneResponse.json()

    assert openingScene["parent_scene_id"] is None

    assert openingScene["from_choice_index"] is None

    assert openingScene["choices"] == [
        {"index": 0, "text": "Board the ship"},
        {"index": 1, "text": "Follow the stranger"},

    ]

    workspaceAfterScene = client.get(f"/projects/{sceneTestProjectId}").json()

    assert workspaceAfterScene["project"]["current_scene_id"] == openingScene["id"]

    assert len(workspaceAfterScene["scenes"]) == 1

    secondSceneResponse = client.post(f"/projects/{sceneTestProjectId}/scenes", json={})

    assert secondSceneResponse.status_code == 400

    assert secondSceneResponse.json()["error"] == "invalid_input"

def testContinueMakesChildandReusesIt(client, monkeypatch):

    monkeypatch.setattr(projectsRouter, "generateJson", fakeSceneGenerator)

    monkeypatch.setattr(scenesRouter, "generateJson", fakeSceneGenerator)

    branchProjectId = client.post("/projects", json={"original_idea": "Pirates"}).json()["id"]

    client.post(f"/projects/{branchProjectId}/concept", json={})

    rootSceneId = client.post(f"/projects/{branchProjectId}/scenes", json={}).json()["id"]

    leftChildResponse = client.post(f"/scenes/{rootSceneId}/continue", json={"choice_index": 0})

    assert leftChildResponse.status_code == 200

    leftChildScene = leftChildResponse.json()

    assert leftChildScene["parent_scene_id"] == rootSceneId

    assert leftChildScene["from_choice_index"] == 0

    rightChildScene = client.post(f"/scenes/{rootSceneId}/continue", json={"choice_index": 1}).json()

    assert rightChildScene["from_choice_index"] == 1

    assert rightChildScene["id"] != leftChildScene["id"]

    leftAgainScene = client.post(f"/scenes/{rootSceneId}/continue", json={"choice_index": 0}).json()

    assert leftAgainScene["id"] == leftChildScene["id"]

    branchWorkspace = client.get(f"/projects/{branchProjectId}").json()

    assert len(branchWorkspace["scenes"]) == 3

    assert branchWorkspace["project"]["current_scene_id"] == leftChildScene["id"]

    assert branchWorkspace["scenes"][0]["selected_choice"] == 0

def testContinueRejectsBadInput(client, monkeypatch):

    monkeypatch.setattr(projectsRouter, "generateJson", fakeSceneGenerator)

    badInputProjectId = client.post("/projects", json={"original_idea": "Pirates"}).json()["id"]

    client.post(f"/projects/{badInputProjectId}/concept", json={})

    badInputSceneId = client.post(f"/projects/{badInputProjectId}/scenes", json={}).json()["id"]

    badChoiceResponse = client.post(f"/scenes/{badInputSceneId}/continue", json={"choice_index": 2})

    assert badChoiceResponse.status_code == 400

    assert badChoiceResponse.json()["error"] == "invalid_input"

    missingSceneResponse = client.post("/scenes/999999/continue", json={"choice_index": 0})

    assert missingSceneResponse.status_code == 404

    assert missingSceneResponse.json()["error"] == "not_found"

def testPatchProjectChangesOnlySentFields(client):

    editTestProjectId = client.post("/projects", json={"original_idea": "Pirates"}).json()["id"]

    titleEditResponse = client.patch(f"/projects/{editTestProjectId}", json={"title": "My New Title"})

    assert titleEditResponse.status_code == 200

    assert titleEditResponse.json()["title"] == "My New Title"

    assert titleEditResponse.json()["original_idea"] == "Pirates"

    blankEditResponse = client.patch(f"/projects/{editTestProjectId}", json={"title": "   "})

    assert blankEditResponse.status_code == 400

    missingProjectEditResponse = client.patch("/projects/999999", json={"title": "Nope"})

    assert missingProjectEditResponse.status_code == 404

def testPatchCurrentSceneMustBeInProject(client, monkeypatch):

    monkeypatch.setattr(projectsRouter, "generateJson", fakeSceneGenerator)

    firstOwnerProjectId = client.post("/projects", json={"original_idea": "Pirates"}).json()["id"]

    client.post(f"/projects/{firstOwnerProjectId}/concept", json={})

    firstOwnerSceneId = client.post(f"/projects/{firstOwnerProjectId}/scenes", json={}).json()["id"]

    secondOwnerProjectId = client.post("/projects", json={"original_idea": "Robots"}).json()["id"]

    client.post(f"/projects/{secondOwnerProjectId}/concept", json={})

    client.post(f"/projects/{secondOwnerProjectId}/scenes", json={})

    wrongSceneResponse = client.patch(f"/projects/{secondOwnerProjectId}", json={"current_scene_id": firstOwnerSceneId})

    assert wrongSceneResponse.status_code == 400

    rightSceneResponse = client.patch(f"/projects/{firstOwnerProjectId}", json={"current_scene_id": firstOwnerSceneId})

    assert rightSceneResponse.status_code == 200

def testPatchCharacterAndScene(client, monkeypatch):

    monkeypatch.setattr(projectsRouter, "generateJson", fakeSceneGenerator)

    monkeypatch.setattr(scenesRouter, "generateJson", fakeSceneGenerator)

    castEditProjectId = client.post("/projects", json={"original_idea": "Pirates"}).json()["id"]

    client.post(f"/projects/{castEditProjectId}/concept", json={})

    editableCharacterId = client.post(f"/projects/{castEditProjectId}/characters", json={"count": 1}).json()["characters"][0]["id"]

    characterEditResponse = client.patch(f"/characters/{editableCharacterId}", json={"role": "first mate"})

    assert characterEditResponse.status_code == 200

    assert characterEditResponse.json()["role"] == "first mate"

    assert characterEditResponse.json()["name"] == "Korra Vain"

    assert client.patch("/characters/999999", json={"role": "cook"}).status_code == 404

    editableSceneId = client.post(f"/projects/{castEditProjectId}/scenes", json={}).json()["id"]

    client.post(f"/scenes/{editableSceneId}/continue", json={"choice_index": 0})

    sceneEditResponse = client.patch(f"/scenes/{editableSceneId}", json={"text": "My own opening."})

    assert sceneEditResponse.status_code == 200

    assert sceneEditResponse.json()["text"] == "My own opening."

    sceneEditWorkspace = client.get(f"/projects/{castEditProjectId}").json()

    assert len(sceneEditWorkspace["scenes"]) == 2

    assert client.patch(f"/scenes/{editableSceneId}", json={"text": ""}).status_code == 400

def fakeRerollGenerator(promptText, outputSchema, requiredFieldNames):

    return {"text": "A brand new version.", "choices": ["Run to the boats on the dock", "Hide in the shack"]}

def testRerollLeafScene(client, monkeypatch):

    monkeypatch.setattr(projectsRouter, "generateJson", fakeSceneGenerator)

    monkeypatch.setattr(scenesRouter, "generateJson", fakeSceneGenerator)

    rerollProjectId = client.post("/projects", json={"original_idea": "Pirates"}).json()["id"]

    client.post(f"/projects/{rerollProjectId}/concept", json={})

    rerollOpeningId = client.post(f"/projects/{rerollProjectId}/scenes", json={}).json()["id"]

    rerollLeafId = client.post(f"/scenes/{rerollOpeningId}/continue", json={"choice_index": 0}).json()["id"]

    sameTextRerollResponse = client.post(f"/scenes/{rerollLeafId}/reroll", json={})

    assert sameTextRerollResponse.status_code == 422

    monkeypatch.setattr(scenesRouter, "generateJson", fakeRerollGenerator)

    leafRerollResponse = client.post(f"/scenes/{rerollLeafId}/reroll", json={})

    assert leafRerollResponse.status_code == 200

    rerolledLeaf = leafRerollResponse.json()

    assert rerolledLeaf["id"] == rerollLeafId

    assert rerolledLeaf["text"] == "A brand new version."

    assert rerolledLeaf["choices"][1] == {"index": 1, "text": "Hide in the shack"}

    assert rerolledLeaf["parent_scene_id"] == rerollOpeningId

    assert rerolledLeaf["from_choice_index"] == 0

    openingRerollResponse = client.post(f"/scenes/{rerollOpeningId}/reroll", json={})

    assert openingRerollResponse.status_code == 400

    assert client.post("/scenes/999999/reroll", json={}).status_code == 404

def testRerollOpeningScene(client, monkeypatch):

    monkeypatch.setattr(projectsRouter, "generateJson", fakeSceneGenerator)

    monkeypatch.setattr(scenesRouter, "generateJson", fakeRerollGenerator)

    soloProjectId = client.post("/projects", json={"original_idea": "Pirates"}).json()["id"]

    client.post(f"/projects/{soloProjectId}/concept", json={})

    soloOpeningId = client.post(f"/projects/{soloProjectId}/scenes", json={}).json()["id"]

    soloRerollResponse= client.post(f"/scenes/{soloOpeningId}/reroll", json={})

    assert soloRerollResponse.status_code == 200

    assert soloRerollResponse.json()["text"] == "A brand new version."

    soloWorkSpace = client.get(f"/projects/{soloProjectId}").json()

    assert len(soloWorkSpace["scenes"]) == 1

    assert soloWorkSpace["project"]["current_scene_id"] == soloOpeningId

def testDeleteProjectRemovesEverything(client, monkeypatch):

    monkeypatch.setattr(projectsRouter, "generateJson", fakeSceneGenerator)

    monkeypatch.setattr(scenesRouter, "generateJson", fakeSceneGenerator)

    doomedProjectId = client.post("/projects", json={"original_idea": "Pirates"}).json()["id"]

    client.post(f"/projects/{doomedProjectId}/concept", json={})

    client.post(f"/projects/{doomedProjectId}/characters", json={"count": 1})

    doomedOpeningSceneId = client.post(f"/projects/{doomedProjectId}/scenes", json={}).json()["id"]

    doomedChildSceneId = client.post(f"/scenes/{doomedOpeningSceneId}/continue", json={"choice_index": 0}).json()["id"]

    keptProjectId = client.post(f"/projects", json={"original_idea": "Robots"}).json()["id"]

    deleteResponse = client.delete(f"/projects/{doomedProjectId}")

    assert deleteResponse.status_code == 204

    assert client.get(f"/projects/{doomedProjectId}").status_code == 404

    assert client.patch(f"/scenes/{doomedChildSceneId}", json={"text": "Still here?"}).status_code == 404

    remainingProjects = client.get("/projects").json()["projects"]

    assert len(remainingProjects) == 1

    assert remainingProjects[0]["id"] == keptProjectId

    assert client.delete(f"/projects/{doomedProjectId}").status_code == 404

def testDeleteCharacter(client, monkeypatch):

    monkeypatch.setattr(projectsRouter, "generateJson", fakeSceneGenerator)

    rosterProjectId = client.post("/projects", json={"original_idea": "Pirates"}).json()["id"]

    client.post(f"/projects/{rosterProjectId}/concept", json={})

    firstCastId = client.post(f"/projects/{rosterProjectId}/characters", json={"count": 1}).json()["characters"][0]["id"]

    client.post(f"/projects/{rosterProjectId}/characters", json={"count": 1})

    characterDeleteResponse = client.delete(f"/characters/{firstCastId}")

    assert characterDeleteResponse.status_code == 204

    assert len(client.get(f"/projects/{rosterProjectId}").json()["characters"]) == 1

    assert client.delete(f"/characters/{firstCastId}").status_code == 404

def testCustomChoiceAddsChoiceAndReusesIt(client, monkeypatch):

    monkeypatch.setattr(projectsRouter, "generateJson", fakeSceneGenerator)

    monkeypatch.setattr(scenesRouter, "generateJson", fakeSceneGenerator)

    customProjectId = client.post("/projects", json={"original_idea": "Pirates"}).json()["id"]

    client.post(f"/projects/{customProjectId}/concept", json={})

    customOpeningId = client.post(f"/projects/{customProjectId}/scenes", json={}).json()["id"]

    customChildResponse = client.post(f"/scenes/{customOpeningId}/continue", json={"custom_action": "Bribe the guard with a sandwich."})

    assert customChildResponse.status_code == 200

    customChildScene = customChildResponse.json()

    assert customChildScene["from_choice_index"] == 2

    customOpeningScene = client.get(f"/projects/{customProjectId}").json()["scenes"][0]

    assert len(customOpeningScene["choices"]) == 3

    assert customOpeningScene["choices"][2] == {"index": 2, "text": "Bribe the guard with a sandwich."}

    assert customOpeningScene["selected_choice"] == 2

    sameActionAgain = client.post(f"/scenes/{customProjectId}/continue", json={"custom_action": " bribe the GUARD with a SANDWICH. "}).json()

    assert sameActionAgain["id"] == customChildScene["id"]

    pickedByIndex = client.post(f"/scenes/{customOpeningId}/continue", json={"choice_index": 2}).json()

    assert pickedByIndex["id"] == customChildScene["id"]

    customWorkspace = client.get(f"/projects/{customProjectId}").json()

    assert len(customWorkspace["scenes"]) == 2

    assert len(customWorkspace["scenes"][0]["choices"]) == 3

def fakeBrokenGenerator(promptText, outputSchema, requiredFieldNames):

    raise ApiError(503, "generation_failed", "The AI service is busy. Please try again later.")

def testCustomChoiceRejectsBadInput(client, monkeypatch):

    monkeypatch.setattr(projectsRouter, "generateJson", fakeSceneGenerator)

    strictProjectId = client.post("/projects", json={"original_idea": "Pirates"}).json()["id"]

    client.post(f"/projects/{strictProjectId}/concept", json={})

    strictSceneId = client.post(f"/projects/{strictProjectId}/scenes", json={}).json()["id"]

    assert client.post(f"/scenes/{strictSceneId}/continue", json={}).status_code == 400

    assert client.post(f"/scenes/{strictSceneId}/continue", json={"choice_index": 0, "custom_action": "Run"}).status_code == 400

    assert client.post(f"/scenes/{strictSceneId}/continue", json={"custom_action": "   "}).status_code == 400

    assert client.post(f"/scenes/{strictSceneId}/continue", json={"custom_action": "a" * 201}).status_code == 400

    monkeypatch.setattr(scenesRouter, "generateJson", fakeBrokenGenerator)

    failedCustomResponse = client.post(f"/scenes/{strictSceneId}/continue", json={"custom_action": "Swim away"})

    assert failedCustomResponse.status_code == 503

    strictOpeningScene = client.get(f"/projects/{strictProjectId}").json()["scenes"][0]

    assert len(strictOpeningScene["choices"]) == 2

def testStorySoFarGoesIntoPrompt(client, monkeypatch):

    capturedPrompts = []
    # every prompt the fake get is saved here

    def recordingGenerator(promptText, outputSchema, requiredFieldNames):

        capturedPrompts.append(promptText)
        # rememeber this prompt

        if "title" in requiredFieldNames:

            return {"title": "Test Game", "premise": "A test premise.", "genre": "adventure", "tone": "hopeful", "setting": "A test harbor."}

        return {"text": "Scene number " + str(len(capturedPrompts)), "choices": ["Go east", "Go west"]}
        # a different scene text every time so we can tell them apart
    
    monkeypatch.setattr(projectsRouter, "generateJson", recordingGenerator)

    monkeypatch.setattr(scenesRouter, "generateJson", recordingGenerator)

    recapProjectId = client.post(f"/projects", json={"original_idea": "Pirates"}).json()["id"]

    client.post(f"/projects/{recapProjectId}/concept", json={})
    # prompt 1 is a concept

    recapOpeningId = client.post(f"/projects/{recapProjectId}/scenes", json={}).json()["id"]
    # "scene number 2"

    recapSecondId = client.post(f"/scenes/{recapOpeningId}/continue", json={"choice_index": 0}).json()["id"]
    # "scene number 3"

    client.post(f"/scenes/{recapSecondId}/continue", json={"choice_index": 1})
    # "scene number 4" and it should remember scene 2

    latestPrompt = capturedPrompts[-1]
    # last item in the list
    # prompt used for scene number 4

    assert "Story so far" in latestPrompt
    # new section is in 

    assert "Scene number 2" in latestPrompt
    # opening scene in recap

    assert "The player chose: Go east" in latestPrompt
    # the players choice from the opening is remembered

    assert "The player chose to: Go west" in latestPrompt
    # the players current choice is still there like before

def testExportProject(client, monkeypatch):

    monkeypatch.setattr(projectsRouter, "generateJson", fakeSceneGenerator)
    
    monkeypatch.setattr(scenesRouter, "generateJson", fakeSceneGenerator)

    exportProjectId = client.post("/projects", json={"original_idea": "Pirates"}).json()["id"]

    emptyExport = client.get(f"/projects/{exportProjectId}/export").json()
    # no scenes just yet

    assert emptyExport["story_so_far"] == []

    client.post(f"/projects/{exportProjectId}/concept", json={})

    client.post(f"/projects/{exportProjectId}/characters", json={"count": 1})

    exportOpeningId = client.post(f"/projects/{exportProjectId}/scenes", json={}).json()["id"]

    client.post(f"/scenes/{exportOpeningId}/continue", json={"choice_index": 1})
    # side branch which shouldn't be in story_so_far

    exportMiddleId = client.post(f"/scenes/{exportOpeningId}/continue", json={"choice_index": 0}).json()["id"]

    exportLastId = client.post(f"/scenes/{exportMiddleId}/continue", json={"choice_index": 1}).json()["id"]

    exportResponse = client.get(f"/projects/{exportProjectId}/export")

    assert exportResponse.status_code == 200

    assert "attachment" in exportResponse.headers["content-disposition"]
    # the browser the user is using will download it

    exportedData = exportResponse.json()

    assert len(exportedData["characters"]) == 1

    assert len(exportedData["all_scenes"]) == 4
    # side branch is included here

    exportedStory = exportedData["story_so_far"]

    assert len(exportedStory) == 3
    # only the path the player is on is here

    assert exportedStory[0]["scene_id"] == exportOpeningId

    assert exportedStory[0]["choice_taken"] == "Board the ship"

    assert exportedStory[1]["choice_taken"] == "Follow the stranger"

    assert exportedStory[2]["scene_id"] == exportLastId

    assert exportedStory[2]["choice_taken"] is None

    assert client.get("/projects/999999/export").status_code == 404

def testCharacterPromptKeepsMainCharacter(client, monkeypatch):

    leadCastPrompts = []
    # every characters prompt gets saved

    def recordingCastGenerator(promptText, outputSchema, requiredFieldNames):

        if "title" in requiredFieldNames:

            return {"title": "Test Tide", "premise": "Captain Elena, a disgraced pirate, hunts for her missing crew.", "genre": "horror", "tone": "mysterious", "setting": "A haunted harbor."}
            # the premise names the hero on purpose
        
        leadCastPrompts.append(promptText)
        # only the charaacter prompts are here

        return {"characters": [{"name": "Name " + str(len(leadCastPrompts)), "role": "sailor", "traits": ["brave", "loud", "cool"], "backstory": "A test backstory."}]}
        # a new name very time so the names dont get confused with each other
    
    monkeypatch.setattr(projectsRouter, "generateJson", recordingCastGenerator)

    heroProjectId = client.post("/projects", json={"original_idea": "Pirates"}).json()["id"]

    client.post(f"/projects/{heroProjectId}/concept", json={})

    client.post(f"/projects/{heroProjectId}/characters", json={"count": 1})
    # the first batch

    client.post(f"/projects/{heroProjectId}/characters", json={"count": 1})
    # the second batch, with one character in the cast

    firstCastPrompt = leadCastPrompts[0]

    secondCastPrompt = leadCastPrompts[1]

    assert "Captain Elena" in firstCastPrompt
    # the premise with the hero's name already in the prompt

    assert "FIRST character must be the main character" in firstCastPrompt
    # the first batch has a rule about the hero

    assert "use that exact name" in firstCastPrompt

    assert "FIRST character must be the main character" not in secondCastPrompt
    # second batch shouldn't need to make the hero again

    assert "do not create another version of them" in secondCastPrompt

def testImportRebuildsExportedProject(client, monkeypatch): 

    monkeypatch.setattr(projectsRouter, "generateJson", fakeSceneGenerator)

    monkeypatch.setattr(scenesRouter, "generateJson", fakeSceneGenerator)

    originalProjectId = client.post("/projects", json={"original_idea": "Pirates"}).json()["id"]

    client.post(f"/projects/{originalProjectId}/concept", json={})

    client.post(f"/projects/{originalProjectId}/characters", json={"count": 1})

    originalOpeningId = client.post(f"/projects/{originalProjectId}/scenes", json={}).json()["id"]

    client.post(f"/scenes/{originalOpeningId}/continue", json={"choice_index": 1})
    # a side branch
    # so the file has a tree and not just a line

    originalMiddleId = client.post(f"/scenes/{originalOpeningId}/continue", json={"choice_index": 0}).json()["id"]

    client.post(f"/scenes/{originalMiddleId}/continue", json={"choice_index": 1})

    exportedFile = client.get(f"/projects/{originalProjectId}/export").json()
    # what the Export button downloads

    importResponse = client.post("/projects/import", json=exportedFile)

    assert importResponse.status_code == 201

    importedProject = importResponse.json()

    assert importedProject["id"] != originalProjectId
    # it's a new project
    # it is not an overwrite of a project

    assert importedProject["title"] == "Test Game"

    importedWorkspace = client.get(f"/projects/{importedProject['id']}").json()

    assert len(importedWorkspace["characters"]) == 1

    assert importedWorkspace["characters"][0]["name"] == "Korra Vain"

    assert len(importedWorkspace["scenes"]) == 4
    # side branch included

    for importedSceneRow in importedWorkspace["scenes"]:

        assert importedSceneRow["project_id"] == importedProject["id"]
        # every scene belongs to the new project

    reExportedFile = client.get(f"/projects/{importedProject['id']}/export").json()

    originalStorySteps = exportedFile["story_so_far"]

    importedStorySteps = reExportedFile["story_so_far"]

    assert len(importedStorySteps) == len(originalStorySteps)

    for stepPosition in range(len(originalStorySteps)):
        # the same storu and choices

        assert importedStorySteps[stepPosition]["text"] == originalStorySteps[stepPosition]["text"]

        assert importedStorySteps[stepPosition]["choice_taken"] == originalStorySteps[stepPosition]["choice_taken"]

    assert len(client.get("/projects").json()["projects"]) == 2
    # the original is still there

def testImportRejectsBrokenFiles(client):

    notAnExportResponse = client.post("/projects/import", json={"hello": "world"})
    # no project parts

    assert notAnExportResponse.status_code == 400

    assert notAnExportResponse.json()["message"] == "This file isn't a valid GameSmith export."

    missingParentFile = {

        "project": {"original_idea": "Pirates", "current_scene_id": 2},

        "all_scenes": [

            {"id": 2, "parent_scene_id": 1, "from_choice_index": 0, "text": "Orphan scene.", "choices": [], "selected_choice": None},
        ],

    }
    # scene 2 says its parent is scene 1, but scene 1 isn't in the file

    assert client.post("/projects/import", json=missingParentFile).status_code == 400

    missingCurrentFile = {

        "project": {"original_idea": "Pirates", "current_scene_id": 99},

        "all_scenes": [

            {"id": 1, "parent_scene_id": None, "from_choice_index": None, "text": "Opening.", "choices": [], "selected_choice": None},

        ],

    }
    # points at scene 99, which doesnt even exist

    assert client.post("/projects/import", json=missingCurrentFile).status_code == 400

    assert client.get("/projects").json() == {"projects": []}
    # nothing got partially saved from the broken files