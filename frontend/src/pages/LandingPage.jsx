import { Link, useNavigate } from "react-router-dom";
import IdeaForm from "../components/IdeaForm";
import { createProject } from "../api/client";
import "../styles/layout/topbar.css";
import "../styles/pages/landing.css";

export default function LandingPage() {
  const navigate = useNavigate();

  async function handleCreate({ original_idea }) {
    const project = await createProject(original_idea);
    navigate(`/projects/${project.id}`);
  }

  return (
    <div className="landing-page">
      <header className="top-bar landing-header">
        <Link to="/" className="brand" aria-label="GameSmith home">
          <span className="brand-icon" aria-hidden="true">G</span>
          GameSmith
        </Link>
        <nav aria-label="Main navigation">
          <Link to="/projects" className="projects-link">All Projects</Link>
        </nav>
      </header>

      <main className="landing-main">
        <div className="landing-home">
          <h1>What game will you create?</h1>
          <p className="landing-subtitle">Start with an idea. Build the world from there.</p>
          <IdeaForm onCreate={handleCreate} />
        </div>
      </main>
    </div>
  );
}
