import { BrowserRouter, Routes, Route } from "react-router-dom";
import { useParams } from "react-router-dom";

import LandingPage from "./pages/LandingPage";
import ProjectListPage from "./pages/ProjectListPage";
import WorkspacePage from "./pages/WorkspacePage";

function WorkspaceRoute() {
  const { id } = useParams();
  return <WorkspacePage key={id} />;
}

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/projects" element={<ProjectListPage />} />
        <Route path="/projects/:id" element={<WorkspaceRoute />} />
      </Routes>
    </BrowserRouter>
  );
}

export default App;