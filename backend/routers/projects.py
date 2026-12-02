from typing import Annotated

from fastapi import APIRouter, Depends, Path, Response
from sqlalchemy.orm import Session

from .. import crud
from ..database import getSession, utcTimestamp
from ..errors import ApiError
from ..geminiService import generateJson

from ..models import (
    CharacterListResponse, CreateCharactersRequest, CreateProjectRequest, EditProjectRequest, ErrorResponse, ImportProjectRequest, ProjectExportResponse, ProjectListResponse,
    ProjectResponse, SceneResponse, WorkspaceResponse,
)
from ..prompts import buildCharactersPrompt, buildConceptPrompt, buildCharactersSchema, buildOpeningScenePrompt, characterListFieldNames, conceptFieldNames, conceptSchema, sceneFieldNames, sceneSchema

router = APIRouter(prefix="/projects", tags=["projects"])
SessionDependency = Annotated[Session, Depends(getSession)]
ProjectId = Annotated[int, Path(gt=0)]
invalidInputResponse = {400: {"model": ErrorResponse}}


@router.post("", response_model=ProjectResponse, status_code=201, responses=invalidInputResponse)
def createProject(body: CreateProjectRequest, session: SessionDependency):
    return crud.createProject(session, body.original_idea)

@router.post("/import", response_model=ProjectResponse, status_code=201, responses=invalidInputResponse)
def importProjectFromFile(importRequest: ImportProjectRequest, importSession: SessionDependency):
    # takes the file exported from the export button and rebuilds it as a new project

    checkedSceneIds = []
    # old scene ids we already saw 

    for checkedScene in importRequest.all_scenes:

        if checkedScene.id in checkedSceneIds:

            raise ApiError(400, "invalid_input", "This file has the same scene twice.")

        if checkedScene.parent_scene_id is not None and checkedScene.parent_scene_id not in checkedSceneIds:

            raise ApiError(400, "invalid_input", "This file has a scene whose earlier scene is missing.")
            # either a child appeared before its parent or the parent itself isnt even in the file

        checkedSceneIds.append(checkedScene.id)
    
    fileCurrentSceneId = importRequest.project.current_scene_id

    if fileCurrentSceneId is not None and fileCurrentSceneId not in checkedSceneIds:

        raise ApiError(400, "invalid_input", "This file's current scene is missing.")
    
    return crud.importProject(importSession, importRequest)


@router.get("", response_model=ProjectListResponse)
def listProjects(session: SessionDependency):
    return {"projects": crud.listProjects(session)}


@router.get(
    "/{id}", response_model=WorkspaceResponse,
    responses={**invalidInputResponse, 404: {"model": ErrorResponse}},
)
def getProject(id: ProjectId, session: SessionDependency):
    project = crud.getProject(session, id)
    if project is None:
        raise ApiError(404, "not_found", "Project not found.")
    return {"project": project, "characters": crud.listCharacters(session, id), "scenes": crud.listScenes(session,id),}

@router.post(
    "/{conceptProjectId}/concept", response_model=ProjectResponse,
    responses={
        **invalidInputResponse, 404: {"model": ErrorResponse},
        422: {"model": ErrorResponse}, 503: {"model": ErrorResponse},
    },
)

def generateConcept(conceptProjectId: ProjectId, conceptSession:
    SessionDependency):
    foundProject = crud.getProject(conceptSession, conceptProjectId)

    if foundProject is None:
        raise ApiError(404, "not_found", "Project not found.")

    conceptPromptText = buildConceptPrompt(foundProject.original_idea)
    generatedConcept = generateJson(conceptPromptText, conceptSchema, conceptFieldNames)

    return crud.saveConcept(conceptSession, foundProject, generatedConcept)

@router.post(
    "/{characterProjectId}/characters", response_model=CharacterListResponse,

    responses={
        **invalidInputResponse, 404: {"model": ErrorResponse}, 409: {"model": ErrorResponse},
        422: {"model": ErrorResponse}, 503: {"model": ErrorResponse},

    },

)
# URL turns into /projects{id}/characters

def generateCharacters(
    characterProjectId: ProjectId,
    characterRequest: CreateCharactersRequest,
    characterSession: SessionDependency,

):

    # characterRequest = the { "count": 3 } body, already checked by Pydantic

    parentProject = crud.getProject(characterSession, characterProjectId)

    if parentProject is None:
        raise ApiError(404, "not_found", "Project not found.")

    if parentProject.title is None:
        raise ApiError(409, "concept_required", "Generate a concept before creating characters.")
    # no concept = nothing for the characters to fit into
    # 409 concept_required comes from our API contract

    existingCharacters = crud.listCharacters(characterSession, characterProjectId)
    existingNames = []

    for existingCharacter in existingCharacters:
        existingNames.append(existingCharacter.name)
    # collect the names already used so Gemini does not repeat them

    requestedCount = characterRequest.count
    characterPromptText = buildCharactersPrompt(parentProject, existingNames, requestedCount)
    characterSchema = buildCharactersSchema(requestedCount)

    generatedReply = generateJson(characterPromptText, characterSchema, characterListFieldNames)
    # geminiService retries, fallback, json check reused
    generatedCharacterList = generatedReply["characters"]

    if len(generatedCharacterList) == 0:
        raise ApiError(422, "invalid_generation", "The AI gave an unusable answer. Please try again.")
    
    for checkedCharacter in generatedCharacterList:
        for neededField in ["name", "role", "traits", "backstory"]:
            if neededField not in checkedCharacter:
                raise ApiError(422, "invalid_generation", "The AI gave an unusable answer. Please try again.")

    savedCharacters = crud.saveCharacters(characterSession, characterProjectId, generatedCharacterList)

    return {"characters": savedCharacters}

@router.post(
    "/{sceneProjectId}/scenes", response_model=SceneResponse,

    responses={
        **invalidInputResponse, 404: {"model": ErrorResponse}, 409: {"model": ErrorResponse},
        422: {"model": ErrorResponse}, 503: {"model": ErrorResponse},

    },
)

def generateOpeningScene(sceneProjectId: ProjectId, sceneSession: SessionDependency):

    storyOwnerProject = crud.getProject(sceneSession, sceneProjectId)

    if storyOwnerProject is None:
        raise ApiError(404, "not_found", "Project not found.")

    if storyOwnerProject.title is None:
        raise ApiError(409, "concept_required", "Generate a concept before creating scenes.")

    existingOpeningScene = crud.getOpeningScene(sceneSession, sceneProjectId)

    if existingOpeningScene is not None:
        raise ApiError(400, "invalid_input", "This project already has an opening scene.")

    sceneCastMembers = crud.listCharacters(sceneSession, sceneProjectId)

    openingPromptText = buildOpeningScenePrompt(storyOwnerProject, sceneCastMembers)

    generatedOpeningScene = generateJson(openingPromptText, sceneSchema, sceneFieldNames)

    generatedChoiceTexts = generatedOpeningScene["choices"]

    if len(generatedChoiceTexts) != 2:
        raise ApiError(422, "invalid_generation", "The AI gave an unusable answer. Please try again.")

    for checkedChoiceText in generatedChoiceTexts:
        if checkedChoiceText.strip() == "":
            raise ApiError(422, "invalid_generation", "The AI gave an unusable answer. Please try again.")

    return crud.saveOpeningScene(sceneSession, storyOwnerProject, generatedOpeningScene)

@router.patch(
    "/{editProjectId}", response_model=ProjectResponse,

    responses={**invalidInputResponse, 404: {"model": ErrorResponse}},

)

def editProject(editProjectId: ProjectId, projectEditRequest: EditProjectRequest, projectEditSession: SessionDependency):

    projectToEdit = crud.getProject(projectEditSession, editProjectId)

    if projectToEdit is None:

        raise ApiError(404, "not_found", "Project not found.")

    sentProjectFields = projectEditRequest.model_dump(exclude_unset=True)

    for sentProjectFieldName in sentProjectFields:

        if sentProjectFieldName != "current_scene_id":

            sentProjectFieldValue = sentProjectFields[sentProjectFieldName]

            if sentProjectFieldValue is None or sentProjectFieldValue.strip() == "":

                raise ApiError(400, "invalid_input", "Edited fields cannot be empty.")
            
    if "current_scene_id" in sentProjectFields:

        pointedSceneId = sentProjectFields["current_scene_id"]

        if pointedSceneId is None:

            raise ApiError(400, "invalid_input", "Scene is not part of this project.")

        pointedScene = crud.getScene(projectEditSession, pointedSceneId)

        if pointedScene is None or pointedScene.project_id != editProjectId:

            raise ApiError(400, "invalid_input", "Scene is not part of this project.")

    return crud.updateProject(projectEditSession, projectToEdit, sentProjectFields)

@router.delete(

    "/{deleteProjectId}", status_code=204,

    responses={**invalidInputResponse, 404: {"model": ErrorResponse}},

)

def deleteProject(deleteProjectId: ProjectId, projectDeleteSession: SessionDependency):

    projectToDelete = crud.getProject(projectDeleteSession, deleteProjectId)

    if projectToDelete is None:

        raise ApiError(404, "not_found", "Project not found.")
    
    crud.deleteProject(projectDeleteSession, projectToDelete)

@router.get(

    "/{exportProjectId}/export", response_model=ProjectExportResponse,

    responses={**invalidInputResponse, 404: {"model": ErrorResponse}},

)

def exportProject(exportProjectId: ProjectId, exportSession: SessionDependency, exportResponse: Response):
    # returns the whole project as a json file downloadable from the browser

    projectToExport = crud.getProject(exportSession, exportProjectId)
    # taking the project

    if projectToExport is None:

        raise ApiError(404, "not_found", "Project not found.")
        # cannot export if there is nothing
    
    exportedStorySteps = []
    # the story in reading order

    if projectToExport.current_scene_id is not None:
        # only make a story if there are scenes

        currentExportScene = crud.getScene(exportSession, projectToExport.current_scene_id)
        # the current scene the player is on 

        exportStoryPath = crud.getStoryPath(exportSession, currentExportScene)
        
        for exportPosition in range(len(exportStoryPath)):
            # go through all scenes on the path

            exportPathScene = exportStoryPath[exportPosition]
            # the scene we are adding currently

            choiceTakenText = None
            # this stays None for the last scene

            if exportPosition + 1 < len(exportStoryPath):
            # theres another scene after

                followingPathScene = exportStoryPath[exportPosition + 1]
                # the scene after

                choiceTakenText = exportPathScene.choices[followingPathScene.from_choice_index]["text"]
                # look for which choices got us there
            
            exportedStorySteps.append({"scene_id": exportPathScene.id, "text": exportPathScene.text, "choice_taken": choiceTakenText})
            # add this step to the story
            # append
    
    exportResponse.headers["Content-Disposition"] = 'attachment; filename="gamesmith-project-' + str(exportProjectId) + '.json"'

    return {
        "exported_at": utcTimestamp(),
        "project": projectToExport,
        "characters": crud.listCharacters(exportSession, exportProjectId),
        "story_so_far": exportedStorySteps,
        "all_scenes": crud.listScenes(exportSession, exportProjectId),

    }
    # everything in one json

