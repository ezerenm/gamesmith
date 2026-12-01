import { useCallback, useEffect, useState } from "react";

import { getWorkspace } from "../api/client";

//Loads project workspace from GET /projects/{id}: { project, characters, scenes }

export default function useProject(projectId) {
    const [project, setProject] = useState(null);
    const [characters, setCharacters] = useState([]);
    const [scenes, setScenes] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(null);

    const [attempt, setAttempt] = useState(0);

    const applyWorkspace = useCallback((data) => {
        setProject(data.project);
        setCharacters(data.characters ?? []);
        setScenes(data.scenes ?? []);
    }, []);

    useEffect(() => {
        let active = true;
        getWorkspace(projectId).then((data) => {
            if (active) applyWorkspace(data);
        })
        .catch((err) => {
            if (active) setError(err);
        })
        .finally(() => {
            if (active) setLoading(false);
        });
        return () => {
            active = false;
        };
    }, [projectId, attempt, applyWorkspace]);

    const retry = useCallback(() => {
        setLoading(true);
        setError(null);
        setAttempt((n) => n + 1);
    }, []);

    const refresh = useCallback(async () => {
        const data = await getWorkspace(projectId);
        applyWorkspace(data);
        return data;
    }, [projectId, applyWorkspace]);

    return { project, characters, scenes, loading, error, retry, refresh,
        setProject, setCharacters, setScenes
    };
}