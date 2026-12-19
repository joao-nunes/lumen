import { Route, Routes } from "react-router";
import styles from "./App.module.css";
import { AuthenticatedLayout } from "./screens/AuthenticatedLayout";
import { ContextScreen } from "./screens/ContextScreen";
import { HelpScreen } from "./screens/HelpScreen";
import { AuthForm } from "./screens/AuthForm";
import { OverviewScreen } from "./screens/OverviewScreen";
import { PrivacyScreen } from "./screens/PrivacyScreen";
import { SafetyPlanScreen } from "./screens/SafetyPlanScreen";
import { ThemeToggle } from "./screens/ThemeToggle";
import { CheckinScreen } from "./screens/CheckinScreen";

export function App() {
  return (
    <div className={styles.page}>
      <div className={styles.content}>
        <Routes>
          <Route path="/login" element={<AuthForm mode="login" />} />
          <Route path="/register" element={<AuthForm mode="register" />} />
          <Route element={<AuthenticatedLayout />}>
            <Route path="/" element={<CheckinScreen />} />
            <Route path="/overview" element={<OverviewScreen />} />
            <Route path="/context" element={<ContextScreen />} />
            <Route path="/privacy" element={<PrivacyScreen />} />
            <Route path="/safety-plan" element={<SafetyPlanScreen />} />
            <Route path="/help" element={<HelpScreen />} />
          </Route>
        </Routes>
      </div>
      <footer className={styles.footer}>
        <p>
          Lumen is not a crisis service. If you are in danger, contact your local emergency number.
        </p>
        <ThemeToggle />
      </footer>
    </div>
  );
}
