//backend default, can be overriden with VITE_API_URL in .env
const BASE = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
    constructor(status, code, message) {
        super(message);
        this.status = status;
        this.code = code;
    }
}

async function request(path, { method ="GET", body } = {}) {
    let res;
    try {
        res = await fetch(`${BASE}${path}`, {
            method,
            headers: body !== undefined ? { "Content-Type": "application/json" } : undefined,
            body: body !== undefined ? JSON.stringify(body) : undefined,
        });
    } catch {
        throw new ApiError(0, "network_error", "Can't reach the server. Is the backend running?");
    }

    if (res.status === 204) return null;

    const data = await res.json().catch(() => null);
    if (!res.ok) {
        throw new ApiError(
            res.status,
            data?.error ?? "unknown_error",
            data?.message ?? "Something went wrong. Please try again."
        );
    }
    return data;
}

//-----------Projects------------

// { projects: [Project, ...] }
export const listProjects = () => request("/projects");

// Project (values are null until concept is generated)
export const createProject = (originalIdea) =>
    request("/projects", { method: "POST", body: { original_idea: originalIdea } });

// { project: Project, characters: [Character], scenes: [Scene] }
export const getWorkspace = (projectId) => request(`/projects/${projectId}`);

//Sends only changed fields
export const updateProject = (projectId, changes) =>
    request(`/projects/${projectId}`, { method: "PATCH", body: changes });

//Deletes project + characters and scenes
export const deleteProject = (projectId) =>
    request(`/projects/${projectId}`, { method: "DELETE" });

//---------AI GENERATION---------

// Fills values from original idea
export const generateConcept = (projectId) =>
    request(`/projects/${projectId}/concept`, { method: "POST", body: {} });

// generate characters
export const generateCharacters = (projectId, count = 3) =>
    request(`/projects/${projectId}/characters`, { method: "POST", body: { count } });

export const generateOpeningScene = (projectId) =>
    request(`/projects/${projectId}/scenes`, { method: "POST", body: {} });

//pick choice
export const chooseChoice = (sceneId, choiceIndex) =>
    request(`/scenes/${sceneId}/continue`, { method: "POST", body: { choice_index: choiceIndex} });

//for creating custom scene
export const customAction = (sceneId, text) =>
    request(`/scenes/${sceneId}/continue`, { method: "POST", body: { custom_action: text} });

//Regenerate scene options
export const rerollScene = (sceneId) =>
    request(`/scenes/${sceneId}/reroll`, { method: "POST", body: {} });

//--------Manual Edits---------

export const updateSceneText = (sceneId, text) =>
    request(`/scenes/${sceneId}`, { method: "PATCH", body: { text } });

// update character values
export const updateCharacter = (characterId, changes) =>
    request(`/characters/${characterId}`, { method: "PATCH", body: changes });

// null values
export const deleteCharacter = (characterid) =>
    request(`/characters/${characterid}`, { method: "DELETE" });

//---------Export---------

export const exportProjectUrl = (projectId) => `${BASE}/projects/${projectId}/export`;

//---------Import---------
export const importProject = (exportedFileData) =>
    request("/projects/import", { method: "POST", body: exportedFileData });