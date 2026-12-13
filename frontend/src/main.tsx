import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { WorkspaceProvider } from "./lib/store";
import App from "./App";
import "./theme.css";
import "./stylesheets/base.css";
import "./stylesheets/auth.css";
import "./stylesheets/overview.css";
import "./stylesheets/sources.css";
import "./stylesheets/review.css";
import "./stylesheets/presentation.css";
import "./stylesheets/workstream-modal.css";
import "./stylesheets/storyboard.css";
createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <WorkspaceProvider>
      <App />
    </WorkspaceProvider>
  </StrictMode>,
);
