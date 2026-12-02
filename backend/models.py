from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CreateProjectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    original_idea: str

    @field_validator("original_idea")
    @classmethod
    def validateOriginalIdea(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Please enter a game idea.")
        # Validate without rewriting the user's saved original idea.
        return value


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    original_idea: str
    title: str | None
    premise: str | None
    genre: str | None
    tone: str | None
    setting: str | None
    current_scene_id: int | None
    created_at: datetime
    updated_at: datetime

class CreateCharactersRequest(BaseModel):
    
    model_config = ConfigDict(extra="forbid")
    # reject any fields we did not ask for

    count: int = Field(default=3, ge=1, le=5)
    # how many characters to create
    # default is 3 if they send {}, ge1 means at least one and le5 means at most 5

class CharacterResponse(BaseModel):
    # the shape of ONE character we send back
    model_config = ConfigDict(from_attributes=True)
    # lets Pydantic read straight from a database Character row

    id: int
    project_id: int
    name: str
    role: str
    traits: list[str]
    backstory: str

class CharacterListResponse(BaseModel):
    
    characters: list[CharacterResponse]

class EditProjectRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    original_idea: str | None = None

    title: str | None = None

    premise: str | None = None

    genre: str | None = None

    tone: str | None = None

    setting: str | None = None

    current_scene_id: int | None = None

class EditCharacterRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    name: str | None = None

    role: str | None = None

    traits: list[str] | None = None

    backstory: str | None = None

class EditSceneRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    text: str

class ContinueSceneRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    choice_index: int | None = None

    custom_action: str | None = None

class SceneChoiceResponse(BaseModel):

    index: int
    text: str

class SceneResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    parent_scene_id: int | None
    from_choice_index: int | None
    text: str
    choices: list[SceneChoiceResponse]
    selected_choice: int | None
    created_at: datetime


class ProjectListResponse(BaseModel):
    projects: list[ProjectResponse]


class WorkspaceResponse(BaseModel):
    project: ProjectResponse
    characters: list[CharacterResponse]
    scenes: list[SceneResponse]

class StoryStepResponse(BaseModel):
    # one step of the story in reading order

    scene_id: int
    text: str
    choice_taken: str | None
    # what the player picked to leave the scene
    # the last one should be None

class ProjectExportResponse(BaseModel):
    # everything about a project in one download

    exported_at: datetime
    project: ProjectResponse
    characters: list[CharacterResponse]
    story_so_far: list[StoryStepResponse]
    all_scenes: list[SceneResponse]

class ImportedProjectFields(BaseModel):
    # the project part of an exported file
    # extra stuff like id or created_at is ignored

    original_idea: str
    title: str | None = None
    premise: str | None = None
    genre: str | None = None
    tone: str | None = None
    setting: str | None = None
    current_scene_id: int | None = None
    # old scene id from the file
    # swapped for the new one when import

class ImportedCharacterFields(BaseModel):
    # one character from the file

    name: str
    role: str
    traits: list[str]
    backstory: str

class ImportedSceneFields(BaseModel):
    # one scene from the file's all scenes list

    id: int
    # the old id, only used to hook the child to its parent
    parent_scene_id: int | None = None
    from_choice_index: int | None = None
    text: str
    choices: list[SceneChoiceResponse]
    selected_choice: int | None = None

class ImportProjectRequest(BaseModel):
    # the whole file the export button downloads
    project: ImportedProjectFields
    characters: list[ImportedCharacterFields] = []
    all_scenes: list [ImportedSceneFields] = []


class ErrorResponse(BaseModel):
    error: str
    message: str
