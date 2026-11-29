from typing import Annotated

from fastapi import APIRouter, Depends, Path

from sqlalchemy.orm import Session

from .. import crud

from ..database import getSession

from ..errors import ApiError

from ..models import CharacterResponse, EditCharacterRequest, ErrorResponse

router = APIRouter(prefix="/characters", tags=["characters"])

CharacterSessionDependency = Annotated[Session, Depends(getSession)]

CharacterId = Annotated[int, Path(gt=0)]

@router.patch(
    "/{editCharacterId}", response_model=CharacterResponse,

    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},

)

def editCharacter(editCharacterId: CharacterId, characterEditRequest: EditCharacterRequest, characterEditSession: CharacterSessionDependency):

    characterToEdit = crud.getCharacter(characterEditSession, editCharacterId)

    if characterToEdit is None:

        raise ApiError(404, "not_found", "Character not found.")

    sentCharacterFields = characterEditRequest.model_dump(exclude_unset=True)

    for sentCharacterFieldName in ["name", "role", "backstory"]:

        if sentCharacterFieldName in sentCharacterFields:

            sentCharacterFieldValue = sentCharacterFields[sentCharacterFieldName]

            if sentCharacterFieldValue is None or sentCharacterFieldValue.strip() == "":

                raise ApiError(400, "invalid_input", "Edited fields cannot be empty.")
    
    if "traits" in sentCharacterFields:

        sentTraitList = sentCharacterFields["traits"]

        if sentTraitList is None or len(sentTraitList) == 0:

            raise ApiError(400, "invalid_input", "A character needs at least one trait.")

    return crud.updateCharacter(characterEditSession, characterToEdit, sentCharacterFields)

@router.delete(

    "/{deleteCharacterId}", status_code=204,

    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},

)

def deleteCharacter(deleteCharacterId: CharacterId, characterDeleteSession: CharacterSessionDependency):

    characterToDelete = crud.getCharacter(characterDeleteSession, deleteCharacterId)

    if characterToDelete is None:

        raise ApiError(404, "not_found", "Character not found.")

    crud.deleteCharacter(characterDeleteSession, characterToDelete)
