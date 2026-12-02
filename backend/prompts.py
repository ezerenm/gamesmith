conceptFieldNames = ["title", "premise", "genre", "tone", "setting"]

conceptSchema = {
    "type": "object",

    "properties": {
        "title": {"type": "string"},
        "premise": {"type": "string"},
        "genre": {"type": "string"},
        "tone": {"type": "string"},
        "setting": {"type": "string"}

    },
    "required": ["title", "premise", "genre", "tone", "setting"],

}

def buildConceptPrompt(gameIdeaText):
    
    conceptInstructions = (
        "You are a genius game designer helping someone develop their game idea.\n"
        "Turn their idea below into a game concept.\n\n"
        "Rules:\n"
        "- title: a short, memorable game title (2 to 6 words)\n"
        "- premise: 2 to 3 sentences about the main character, their goal, and what stands in their way\n"
        "- genre: 1 to 3 words, like \"action adventure\" or \"cozy farming sim\"\n"
        "- tone: 2 to 3 words separated by commas, like \"hopeful, swashbuckling\"\n"
        "- setting: one sentence describing where and when the game takes place\n\n"
        "Game idea: " + gameIdeaText
    )

    return conceptInstructions

characterListFieldNames = ["characters"]
# generateJson checks this key exists in Gemini's answer

def buildCharactersSchema(howManyCharacters):
    # builds thee schema fresh anytime
    # the count can change

    oneCharacterShape = {
        "type": "object",
        "properties": {

            "name": {"type": "string"},
            "role": {"type": "string"},
            "traits": {"type": "array", "items": {"type": "string"}},
            # an array where every item is a string
            "backstory": {"type": "string"},
        },
        "required": ["name", "role", "traits", "backstory"],
    }
    # what one character should look like

    charactersWrapperSchema = {
        "type": "object",
        "properties": {
            "characters": {
                "type": "array",
                "items": oneCharacterShape,
                # every item in the list must match the shape above
                "minItems": howManyCharacters,
                "maxItems": howManyCharacters,
                # exactly this many, no more and no less
            },
        },
        "required": ["characters"],

    }
    
    return charactersWrapperSchema

def buildCharactersPrompt(storyProject, takenNames, characterCount):
    # storyProject = the project row
    # takenNames = names already used

    namesAlreadyUsed = "none yet"

    if len(takenNames) > 0:
        namesAlreadyUsed = ", ".join(takenNames)
    # turns ["Dude", "Bro"] into "Dude, Bro"

    leadCharacterRule = ""
    # extra rule about the main character from the premise

    if len(takenNames) == 0:
        # the first group of characters, so the hero isn't made yet

        leadCharacterRule = (
            "- the FIRST character must be the main character as described in the premise\n"
            "- if the premise gives that character a name, use that exact name and do not rename them\n"
            "if the premise does not name them, give them a name that fits the setting\n"

        )

    else:
        # hero already exists

        leadCharacterRule = "- the main character from the premise already exists, do not create another version of them\n"

    characterInstructions = (
        "You are a genius game designer creating characters for a game.\n"
        "Create exactly " + str(characterCount) + " new characters that fit this game.\n\n"
        "Game title: " + storyProject.title + "\n"
        "Premise: " + storyProject.premise + "\n"
        "Genre: " + storyProject.genre + "\n"
        "Tone: " + storyProject.tone + "\n"
        "Setting: " + storyProject.setting + "\n"
        "Characters that already exist (do not repeat these names): " + namesAlreadyUsed + "\n\n"
        "Rules for each character:\n"
        "- name: a first name and last name that fits the setting\n"
        "- role: 1 to 3 words describing their part in the story, like \"first mate\" or \"rival captain\"\n"
        "- traits: exactly 3 personality traits, one or two words each\n"
        "- backstory: 1 to 2 sentences that connect them to the premise\n" + leadCharacterRule +
        "Give the characters different roles so the cast feels varied."

    )
    # the concept that goes into the prompt so characters fit their game

    return characterInstructions

sceneFieldNames = ["text", "choices"]

sceneSchema = {
    "type": "object",

    "properties": {
        "text": {"type": "string"},
        "choices": {
            "type": "array",
            "items": {"type": "string"},
            "minItems": 2,
            "maxItems": 2,

        },
    },
    "required": ["text", "choices"],

}

def buildOpeningScenePrompt(sceneStoryProject, castMembers):

    castDescription = "No characters yet. You may invent minor characters if needed.\n"

    if len(castMembers) > 0:

        castDescription = ""

        for oneCastMember in castMembers:

            castDescription = castDescription + "- " + oneCastMember.name + " (" + oneCastMember.role + "): " + oneCastMember.backstory + "\n"
    
    openingSceneInstructions = (
        "You are a genius game writer creating the opening scene of a branching story game.\n\n"
        "Game title: " + sceneStoryProject.title + "\n"
        "Premise: " + sceneStoryProject.premise + "\n"
        "Genre: " + sceneStoryProject.genre + "\n"
        "Tone: " + sceneStoryProject.tone + "\n"
        "Setting: " + sceneStoryProject.setting + "\n\n"
        "Characters:\n" + castDescription + "\n"
        "Rules:\n"
        "- text: the opening scene in 1 to 2 short paragraphs, written in second person (\"you\")\n"
        "- use at least one of the characters above if there are any\n"
        "- end the scene at a moment where the player has to make a decision\n"
        "- choices: exactly 2 different actions the player can take, each under 12 words\n"
    )

    return openingSceneInstructions

storySoFarSceneLimit = 6
# only send the last six scenes so the prompt doesn't get too big

def buildStorySoFarText(storyPathScenes):
    # turns the path of scenes into a recap for google gemini
    # storyPathScenes is opening first, then current scene last order

    earlierSceneCount = len(storyPathScenes) - 1
    # the last scene is already "what just happened" so we skip

    if earlierSceneCount <= 0:

        return "This is the start of the story.\n"
        # nothing is before, so there is no recap to really give

    startPosition = 0

    if earlierSceneCount > storySoFarSceneLimit:

        startPosition = earlierSceneCount - storySoFarSceneLimit
        # if the story is long, skip the oldest scenes and keep just the latest six

    storySoFarText = ""
    # we buld the recap string up one scene at a time

    for scenePosition in range(startPosition, earlierSceneCount):
        # go through each of the earlier scenes in order

        earlierScene = storyPathScenes[scenePosition]
        # the scene we're currently summarizing 

        nextSceneOnPath = storyPathScenes[scenePosition + 1]
        # the scene that came after it

        takenChoiceText = earlierScene.choices[nextSceneOnPath.from_choice_index]["text"]

        # from_choice_index tell is which choice led to the next scene

        storySoFarText = storySoFarText + "- " + earlierScene.text + "\n"
        # add what happened in that scene contect

        storySoFarText = storySoFarText + " The player chose: " + takenChoiceText + "\n"
        # add what the player picked there
    
    return storySoFarText

def buildNextScenePrompt(nextSceneProject, nextSceneCast, previousSceneText, chosenActionText, storySoFarText):

    nextCastDescription = "There are no characters yet. You may invent minor characters for the story if it makes sense / needed.\n"

    if len(nextSceneCast) > 0:

        nextCastDescription = ""

        for oneNextCastMember in nextSceneCast:

            nextCastDescription = nextCastDescription + "- " + oneNextCastMember.name + " (" + oneNextCastMember.role + "): " + oneNextCastMember.backstory + "\n"

    nextSceneInstructions = (
        "You are a genius game writer continuing a branching story game.\n\n"
        "Game title: " + nextSceneProject.title + "\n"
        "Premise: " + nextSceneProject.premise + "\n"
        "Genre: " + nextSceneProject.genre + "\n"
        "Tone: " + nextSceneProject.tone + "\n"
        "Setting: " + nextSceneProject.setting + "\n\n"
        "Characters:\n" + nextCastDescription + "\n"
        "Story so far (oldest first):\n" + storySoFarText + "\n"
        "What just happened:\n" + previousSceneText + "\n\n"
        "The player chose to: " + chosenActionText + "\n\n"
        "Rules:\n"
        "- text: the next scene in 1 to 2 short paragraphs, written in second person (\"you\")\n"
        "- you must start by showing what happened based on the player's choice\n"
        "- characters have to be relevant, keep the characters and events consistent with what just occurred in the story so far\n"
        "- end the scene at a moment where the player has to make a decision\n"
        "- choices: exactly 2 different actions the player can take, each under 12 words\n"
        
    )

    return nextSceneInstructions