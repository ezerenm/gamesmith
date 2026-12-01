import { Link } from "react-router-dom";

import { exportProjectUrl } from "../api/client";

import "../styles/layout/topbar.css";

export default function TopBar({ project }) {
  return (
    <header className="top-bar">
      <Link to="/" className="brand">
        <span className="brand-icon" aria-hidden="true">G</span>
        GameSmith
      </Link>

      <div className="project-context">
        <span className="project-context-label">Narrative workspace</span>
        <span className="project-title">
        {project?.title || "Untitled Project"}
        </span>
      </div>

      <div className="top-bar-actions">
        {/* groups the buttons on the right side */}

        {project?.id && (
          <a href={exportProjectUrl(project.id)} className="export-link">
            Export
          </a>
        )}
        {/* only shows when a project is open */}

      <Link to="/projects" className="projects-link">
        All Projects
      </Link>
      </div>
    </header>
  );
}
