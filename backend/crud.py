from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .database import Character, Project, Scene, utcTimestamp


def createProject(session: Session, originalIdea: str) -> Project:
    timestamp = utcTimestamp()
    project = Project(
        original_idea=originalIdea, created_at=timestamp, updated_at=timestamp
    )
    try:
        session.add(project)
        session.commit()
        session.refresh(project)
    except Exception:
        session.rollback()
        raise
    return project


def getProject(session: Session, projectId: int) -> Project | None:
    return session.get(Project, projectId)


def listProjects(session: Session) -> list[Project]:
    return list(session.scalars(select(Project).order_by(Project.id)))

def saveConcept(conceptDbSession: Session, targetProject: Project, conceptValues: dict) -> Project:
    targetProject.title = conceptValues["title"]
    targetProject.premise = conceptValues["premise"]
    targetProject.genre = conceptValues["genre"]
    targetProject.tone = conceptValues["tone"]
    targetProject.setting = conceptValues["setting"]

    try:
        conceptDbSession.commit()
        conceptDbSession.refresh(targetProject)

    except Exception:
        conceptDbSession.rollback()
        raise
    return targetProject

def listCharacters(rosterDbSession: Session, rosterProjectId: int) -> list[Character]:
    # gets ecery character from one project, oldest is first

    characterQuery = (
        select(Character)
        .where(Character.project_id == rosterProjectId)
        .order_by(Character.id)

    )

    return list(rosterDbSession.scalars(characterQuery))

def saveCharacters(castDbSession: Session, castProjectId: int, generatedCast: list) -> list[Character]:
    # turns Gemini's list of dicts into database rows

    newCharacterRows = []

    for oneGeneratedCharacter in generatedCast:

        characterRow = Character(
            project_id=castProjectId,
            name=oneGeneratedCharacter["name"],
            role=oneGeneratedCharacter["role"],
            traits=oneGeneratedCharacter["traits"],
            backstory=oneGeneratedCharacter["backstory"],

        )
        # one new row, filled from one character dict

        castDbSession.add(characterRow)
        # staged, hasn't saved yet
        newCharacterRows.append(characterRow)

    try:
        castDbSession.commit()
        # saves all of them at once

        for savedRow in newCharacterRows:
            castDbSession.refresh(savedRow)
            # reloads each one so it has its new id
    
    except Exception:
        castDbSession.rollback()
        # if saving fails, undo everything
        raise
    
    return newCharacterRows

def listScenes(sceneListDbSession: Session, sceneListProjectId: int) -> list[Scene]:

    sceneQuery = (
        select(Scene)
        .where(Scene.project_id == sceneListProjectId)
        .order_by(Scene.id)

    )

    return list(sceneListDbSession.scalars(sceneQuery))

def getOpeningScene(openingCheckDbSession: Session, openingCheckProjectId: int) -> Scene | None:

    openingSceneQuery = (
        select(Scene)
        .where(Scene.project_id == openingCheckProjectId)
        .where(Scene.parent_scene_id.is_(None))

    )

    return openingCheckDbSession.scalars(openingSceneQuery).first()

def saveOpeningScene(openingDbSession: Session, openingProject: Project, generatedSceneValues: dict) -> Scene:

    numberedChoices = []

    choiceNumber = 0

    for oneChoiceText in generatedSceneValues["choices"]:

        numberedChoices.append({"index": choiceNumber, "text": oneChoiceText})

        choiceNumber = choiceNumber + 1

    openingSceneRow = Scene(
        project_id=openingProject.id,
        parent_scene_id=None,
        from_choice_index=None,
        text=generatedSceneValues["text"],
        choices=numberedChoices,
        selected_choice=None,

    )

    try:

        openingDbSession.add(openingSceneRow)

        openingDbSession.flush()

        openingProject.current_scene_id = openingSceneRow.id

        openingDbSession.commit()

        openingDbSession.refresh(openingSceneRow)

    except Exception:
        openingDbSession.rollback()
        raise
    
    return openingSceneRow

def getScene(sceneLookupDbSession: Session, lookupSceneId: int) -> Scene | None:

    return sceneLookupDbSession.get(Scene, lookupSceneId)

def findChildScene(childCheckDbSession: Session, childParentSceneId: int, childChoiceIndex: int) -> Scene | None:

    childSceneQuery = (

        select(Scene)
        .where(Scene.parent_scene_id == childParentSceneId)
        .where(Scene.from_choice_index == childChoiceIndex)

    )

    return childCheckDbSession.scalars(childSceneQuery).first()

def moveToExistingChild(revisitDbSession: Session, revisitParentScene: Scene, revisitProject: Project, revisitChildScene: Scene, revisitChoiceIndex: int) -> Scene:

    revisitParentScene.selected_choice = revisitChoiceIndex

    revisitProject.current_scene_id = revisitChildScene.id

    try:

        revisitDbSession.commit()

        revisitDbSession.refresh(revisitChildScene)

    except Exception:

        revisitDbSession.rollback()

        raise
        
    return revisitChildScene
    
def saveChildScene(childDbSession: Session, childParentScene: Scene, childProject: Project, pickedChoiceIndex: int, generatedChildValues: dict) -> Scene:

    childNumberedChoices = []

    childChoiceNumber = 0

    for oneChildChoiceText in generatedChildValues["choices"]:

        childNumberedChoices.append({"index": childChoiceNumber, "text": oneChildChoiceText})

        childChoiceNumber = childChoiceNumber + 1
    
    childSceneRow = Scene (

        project_id=childProject.id,

        parent_scene_id=childParentScene.id,

        from_choice_index=pickedChoiceIndex,

        text=generatedChildValues["text"],

        choices=childNumberedChoices,

        selected_choice=None,

    )

    try:

        childDbSession.add(childSceneRow)

        childDbSession.flush()

        childParentScene.selected_choice = pickedChoiceIndex

        childProject.current_scene_id = childSceneRow.id

        childDbSession.commit()

        childDbSession.refresh(childSceneRow)

    except Exception:

        childDbSession.rollback()

        raise
    
    return childSceneRow

def updateProject(projectEditDbSession: Session, editableProject: Project, projectChanges: dict) -> Project:

    if "original_idea" in projectChanges:

        editableProject.original_idea = projectChanges["original_idea"]
    
    if "title" in projectChanges:

        editableProject.title = projectChanges["title"]

    if "premise" in projectChanges:

        editableProject.premise = projectChanges["premise"]

    if "genre" in projectChanges:

        editableProject.genre= projectChanges["genre"]
    
    if "tone" in projectChanges:

        editableProject.tone = projectChanges["tone"]

    if "setting" in projectChanges:

        editableProject.setting= projectChanges["setting"]
    
    if "current_scene_id" in projectChanges:

        editableProject.current_scene_id = projectChanges["current_scene_id"]
    
    try:

        projectEditDbSession.commit()

        projectEditDbSession.refresh(editableProject)

    except Exception:

        projectEditDbSession.rollback()

        raise

    return editableProject

def getCharacter(characterLookupDbSession: Session, lookupCharacterId: int) -> Character | None:

    return characterLookupDbSession.get(Character, lookupCharacterId)

def updateCharacter(characterEditDbSession: Session, editableCharacter: Character, characterChanges: dict) -> Character:

    if "name" in characterChanges:

        editableCharacter.name = characterChanges["name"]
    
    if "role" in characterChanges:
        
        editableCharacter.role = characterChanges["role"]
    
    if "traits" in characterChanges:
        
        editableCharacter.traits = characterChanges["traits"]
    
    if "backstory" in characterChanges:
        
        editableCharacter.backstory = characterChanges["backstory"]
    
    try:

        characterEditDbSession.commit()
    
        characterEditDbSession.refresh(editableCharacter)

    except Exception:
    
        characterEditDbSession.rollback()

        raise

    return editableCharacter

def updateSceneText(sceneEditDbSession: Session, editableScene: Scene, newSceneText: str) -> Scene:

    editableScene.text = newSceneText

    try:

        sceneEditDbSession.commit()

        sceneEditDbSession.refresh(editableScene)
    
    except Exception:
        
        sceneEditDbSession.rollback()

        raise
    
    return editableScene

def deleteProject(projectDeleteDbSession: Session, doomedProject: Project) -> None:

    doomedProjectId = doomedProject.id

    try:

        projectDeleteDbSession.execute(delete(Scene).where(Scene.project_id == doomedProjectId))

        projectDeleteDbSession.execute(delete(Character).where(Character.project_id == doomedProjectId))

        projectDeleteDbSession.delete(doomedProject)

        projectDeleteDbSession.commit()

    except Exception:

        projectDeleteDbSession.rollback()

        raise
    
def deleteCharacter(characterDeleteDbSession: Session, doomedCharacter: Character) -> None:

    try:

        characterDeleteDbSession.delete(doomedCharacter)

        characterDeleteDbSession.commit()
    
    except Exception:

        characterDeleteDbSession.rollback()

        raise
    
def sceneHasChildren(childrenCheckDbSession: Session, checkedParentSceneId: int) -> bool:

    anyChildQuery = select(Scene).where(Scene.parent_scene_id == checkedParentSceneId)

    firstFoundChild = childrenCheckDbSession.scalars(anyChildQuery).first()

    if firstFoundChild is None:

        return False
    
    return True

def saveRerolledScene(rerollDbSession: Session, rerolledScene: Scene, rerollProject: Project, rerolledValues: dict) -> Scene:

    rerolledNumberedChoices = []

    rerolledChoiceNumber = 0

    for oneRerolledChoiceText in rerolledValues["choices"]:

        rerolledNumberedChoices.append({"index": rerolledChoiceNumber, "text": oneRerolledChoiceText})

        rerolledChoiceNumber = rerolledChoiceNumber + 1

    rerolledScene.text = rerolledValues["text"]

    rerolledScene.choices = rerolledNumberedChoices

    rerolledScene.selected_choice = None

    rerollProject.current_scene_id = rerolledScene.id

    try:

        rerollDbSession.commit()

        rerollDbSession.refresh(rerolledScene)

    except Exception:

        rerollDbSession.rollback()

        raise

    return rerolledScene

def addCustomChoice(customChoiceScene: Scene, customChoiceText: str) -> int:

    updatedChoiceList = []

    for existingChoiceItem in customChoiceScene.choices:

        updatedChoiceList.append(existingChoiceItem)

    newCustomChoiceIndex = len(updatedChoiceList)

    updatedChoiceList.append({"index": newCustomChoiceIndex, "text": customChoiceText})

    customChoiceScene.choices = updatedChoiceList

    return newCustomChoiceIndex

def getStoryPath(pathDbSession: Session, pathEndScene: Scene) -> list[Scene]:
    # looks back up the story tree so far and gives the story back in order
    # starts with opening

    storyPathScenes = []

    walkingScene = pathEndScene
    # start at the scene the user is on

    while walkingScene is not None:
        # keep climbing until we run out of parents

        storyPathScenes.insert(0, walkingScene)
        # insert it at the front so the opening ends up first

        if walkingScene.parent_scene_id is None:

            walkingScene = None
            # if there is no parent, we're at the opening scene

        else:
            
            walkingScene = pathDbSession.get(Scene, walkingScene.parent_scene_id)
            # moving up one step to the parent scene
    
    return storyPathScenes

def importProject(importDbSession: Session, importedFileData) -> Project:
    # rebuilds an entire project from the exported file
    # everything is saved in one go
    # if something is wrong / breaks, nothing is saved at all

    importTimestamp = utcTimestamp()

    importedProjectFields = importedFileData.project
    # the project part of the file

    rebuiltProject = Project(

        original_idea=importedProjectFields.original_idea,
        title=importedProjectFields.title,
        premise=importedProjectFields.premise,
        genre=importedProjectFields.genre,
        tone=importedProjectFields.tone,
        setting=importedProjectFields.setting,
        created_at=importTimestamp,
        updated_at=importTimestamp,

    )

    oldToNewSceneIds = {}
    # old scene if from the file to
    # new scene id in our databae 

    try:

        importDbSession.add(rebuiltProject)

        importDbSession.flush()
        # flush gives the project its new id 

        for importedCharacter in importedFileData.characters:

            rebuiltCharacter = Character(

                project_id=rebuiltProject.id,
                name=importedCharacter.name,
                role=importedCharacter.role,
                traits=importedCharacter.traits,
                backstory=importedCharacter.backstory,

            )

            importDbSession.add(rebuiltCharacter)
        
        for importedScene in importedFileData.all_scenes:
            # parents should always come before the child in the file

            newParentSceneId = None
            # will stay None for the opening scene

            if importedScene.parent_scene_id is not None:

                newParentSceneId = oldToNewSceneIds[importedScene.parent_scene_id]
                # swap the old parent id for the newest one

            rebuiltChoices = []

            for importedChoice in importedScene.choices:

                rebuiltChoices.append({"index": importedChoice.index, "text": importedChoice.text})
                # plain dicts the database stores

            rebuiltScene = Scene(

                project_id=rebuiltProject.id,
                parent_scene_id=newParentSceneId,
                from_choice_index=importedScene.from_choice_index,
                text=importedScene.text,
                choices=rebuiltChoices,
                selected_choice=importedScene.selected_choice,

            )

            importDbSession.add(rebuiltScene)

            importDbSession.flush()
            # gives the scene its new id so its children can use it to find them

            oldToNewSceneIds[importedScene.id] = rebuiltScene.id

        if importedProjectFields.current_scene_id is not None:

            rebuiltProject.current_scene_id = oldToNewSceneIds[importedProjectFields.current_scene_id]
            # put the player back on the same scene they were on
        
        importDbSession.commit()

        importDbSession.refresh(rebuiltProject)

    except Exception:

        importDbSession.rollback()
        # indo the partially built project

        raise

    return rebuiltProject

    

