from typing import Annotated

from fastapi import APIRouter, Depends, Path

from sqlalchemy.orm import Session

from .. import crud

from ..database import getSession

from ..errors import ApiError

from ..geminiService import generateJson

from ..models import ContinueSceneRequest, EditSceneRequest, ErrorResponse, SceneResponse

from ..prompts import buildNextScenePrompt, buildOpeningScenePrompt, buildStorySoFarText, sceneFieldNames, sceneSchema

router = APIRouter(prefix="/scenes", tags=["scenes"])

SceneSessionDependency = Annotated[Session, Depends(getSession)]

SceneId = Annotated[int, Path(gt=0)]

@router.post(
    "/{continueSceneId}/continue", response_model=SceneResponse,

    responses={

        400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}, 503: {"model": ErrorResponse},

    },
)

def continueScene(continueSceneId: SceneId, continueRequest: ContinueSceneRequest, continueSession: SceneSessionDependency):

    parentScene = crud.getScene(continueSession, continueSceneId)

    if parentScene is None:

        raise ApiError(404, "not_found", "Scene not found.")

    sentChoiceIndex = continueRequest.choice_index

    sentCustomAction = continueRequest.custom_action

    if sentChoiceIndex is None and sentCustomAction is None:

        raise ApiError(400, "invalid_input", "Pick a choice or type your own action.")

    if sentChoiceIndex is not None and sentCustomAction is not None:

        raise ApiError(400, "invalid_input", "Send a choice or your own action, do not send both.")

    isNewCustomChoice = False

    cleanedCustomAction = ""

    if sentCustomAction is not None:

        cleanedCustomAction = sentCustomAction.strip()

        if cleanedCustomAction == "":

            raise ApiError(400, "invalid_input", "Your action cannot be empty.")

        if len(cleanedCustomAction) > 200:

            raise ApiError(400, "invalid_input", "Keep your action under 200 characters please.")
        
        pickedChoiceIndex = -1

        for alreadyThereChoice in parentScene.choices:

            if alreadyThereChoice["text"].strip().lower() == cleanedCustomAction.lower():

                pickedChoiceIndex = alreadyThereChoice["index"]
        
        if pickedChoiceIndex == -1:

            isNewCustomChoice = True

            pickedChoiceIndex = len(parentScene.choices)

    else:

        pickedChoiceIndex = continueRequest.choice_index

        if pickedChoiceIndex < 0 or pickedChoiceIndex >= len(parentScene.choices):

            raise ApiError(400, "invalid_input", "That choice does not exist in this scene.")

    sceneOwnerProject = crud.getProject(continueSession, parentScene.project_id)

    existingChildScene = crud.findChildScene(continueSession, parentScene.id, pickedChoiceIndex)

    if existingChildScene is not None:

        return crud.moveToExistingChild(continueSession, parentScene, sceneOwnerProject, existingChildScene, pickedChoiceIndex)
    
    if isNewCustomChoice:

        pickedChoiceText = cleanedCustomAction
    
    else:

        pickedChoiceText = parentScene.choices[pickedChoiceIndex]["text"]

    nextSceneCastMembers = crud.listCharacters(continueSession, sceneOwnerProject.id)

    continueStoryPath = crud.getStoryPath(continueSession, parentScene)
    # every scene from the opening down to the one the player currently is

    continueStorySoFar = buildStorySoFarText(continueStoryPath)
    # turn that path into a recap that google gemini can process
    
    nextScenePromptText = buildNextScenePrompt(sceneOwnerProject, nextSceneCastMembers, parentScene.text, pickedChoiceText, continueStorySoFar)

    generatedNextScene = generateJson(nextScenePromptText, sceneSchema, sceneFieldNames)

    nextChoiceTexts = generatedNextScene["choices"]

    if len(nextChoiceTexts) != 2:

        raise ApiError(422, "invalid_generation", "The AI gave an unusable answer. Please try again.")

    for checkedNextChoiceText in nextChoiceTexts:

        if checkedNextChoiceText.strip() == "":

            raise ApiError(422, "invalid_generation", "The AI gave an unusable answer. Please try again.")
    
    if isNewCustomChoice:

        crud.addCustomChoice(parentScene, cleanedCustomAction)
    
    return crud.saveChildScene(continueSession, parentScene, sceneOwnerProject, pickedChoiceIndex, generatedNextScene)

@router.patch(
    "/{editSceneId}", response_model=SceneResponse,

    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},


)

def editScene(editSceneId: SceneId, sceneEditRequest: EditSceneRequest, sceneEditSession: SceneSessionDependency):

    sceneToEdit = crud.getScene(sceneEditSession, editSceneId)

    if sceneToEdit is None:

        raise ApiError(404, "not_found", "Scene not found.")

    if sceneEditRequest.text.strip() == "":

        raise ApiError(400, "invalid_input", "Scene text cannot be empty.")

    return crud.updateSceneText(sceneEditSession, sceneToEdit, sceneEditRequest.text)

@router.post(
    "/{rerollSceneId}/reroll", response_model=SceneResponse,

    responses = {

        400: {"model": ErrorResponse}, 404: {"model": ErrorResponse},

        422: {"model": ErrorResponse}, 503: {"model": ErrorResponse},

    },
)

def rerollScene(rerollSceneId: SceneId, rerollSession: SceneSessionDependency):

    sceneToReroll = crud.getScene(rerollSession, rerollSceneId)

    if sceneToReroll is None:

        raise ApiError(404, "not_found", "Scene not found.")

    if crud.sceneHasChildren(rerollSession, sceneToReroll.id):

        raise ApiError(400, "invalid_input", "This scene already has scenes that come after it, you cannot reroll it now.")

    rerollProject = crud.getProject(rerollSession, sceneToReroll.project_id)

    rerollCastMembers = crud.listCharacters(rerollSession, rerollProject.id)

    if sceneToReroll.parent_scene_id is None:

        rerollPromptText = buildOpeningScenePrompt(rerollProject, rerollCastMembers)

    else:

        rerollParentScene = crud.getScene(rerollSession, sceneToReroll.parent_scene_id)

        rerollChoiceText = rerollParentScene.choices[sceneToReroll.from_choice_index]["text"]

        rerollStoryPath = crud.getStoryPath(rerollSession, rerollParentScene)

        rerollStorySoFar = buildStorySoFarText(rerollStoryPath)

        rerollPromptText = buildNextScenePrompt(rerollProject, rerollCastMembers, rerollParentScene.text, rerollChoiceText, rerollStorySoFar)

    rerollPromptText = rerollPromptText + "\nThe user rejected this version. DO NOT copy or reuse its sentences:\n" + sceneToReroll.text + "\n"

    rerollPromptText = rerollPromptText + "Write a brand new scene with different wording and different turns of events.\n"

    rerolledSceneValues = generateJson(rerollPromptText, sceneSchema, sceneFieldNames)

    if rerolledSceneValues["text"].strip() == sceneToReroll.text.strip():

        raise ApiError(422, "invalid_generation", "The AI repeated the same scene. Please try again.")

    rerolledChoiceTexts = rerolledSceneValues["choices"]

    if len(rerolledChoiceTexts) != 2:

        raise ApiError(422, "invalid_generation", "The AI gave an unusable answer. Please try again.")
        
    for checkedRerolledChoiceText in rerolledChoiceTexts:

        if checkedRerolledChoiceText.strip() == "":

            raise ApiError(422, "invalid_generation", "The AI gave an unusable answer. Please try again.")

    
    return crud.saveRerolledScene(rerollSession, sceneToReroll, rerollProject, rerolledSceneValues)

