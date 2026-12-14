import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./state/AuthContext.tsx";
import { ToastProvider } from "./state/ToastContext.tsx";
import { WorkspaceProvider } from "./state/WorkspaceContext.tsx";
import { LiveRunProvider } from "./state/LiveRunContext.tsx";
import { LocaleProvider } from "./state/LocaleContext.tsx";
import { CoachChatProvider } from "./state/CoachChatContext.tsx";
import { ToastHost } from "./components/ToastHost.tsx";
import { AppShell } from "./app/AppShell.tsx";
import { LoginScreen } from "./screens/LoginScreen.tsx";
import { DashboardScreen } from "./screens/athlete/DashboardScreen.tsx";
import { LogWorkoutScreen } from "./screens/athlete/LogWorkoutScreen.tsx";
import { LiveRunScreen } from "./screens/athlete/LiveRunScreen.tsx";
import { HistoryScreen } from "./screens/athlete/HistoryScreen.tsx";
import { CoachPlanScreen } from "./screens/athlete/CoachPlanScreen.tsx";
import { TrainingLoadScreen } from "./screens/athlete/TrainingLoadScreen.tsx";
import { BodyStatusScreen } from "./screens/athlete/BodyStatusScreen.tsx";
import { MethodScreen } from "./screens/athlete/MethodScreen.tsx";
import { TeamScreen } from "./screens/athlete/TeamScreen.tsx";
import { SettingsLayout } from "./screens/athlete/settings/SettingsLayout.tsx";
import { ProfileSettings } from "./screens/athlete/settings/ProfileSettings.tsx";
import { SecuritySettings } from "./screens/athlete/settings/SecuritySettings.tsx";
import { PrivacySettings } from "./screens/athlete/settings/PrivacySettings.tsx";
import { IntegrationSettings } from "./screens/athlete/settings/IntegrationSettings.tsx";
import { TeamOverviewScreen } from "./screens/coach/TeamOverviewScreen.tsx";
import { AthleteDetailScreen } from "./screens/coach/AthleteDetailScreen.tsx";
import { AssignmentsScreen } from "./screens/coach/AssignmentsScreen.tsx";
import { ScheduleReviewScreen } from "./screens/coach/ScheduleReviewScreen.tsx";
import { CoachChatScreen } from "./screens/CoachChatScreen.tsx";
// self-hosted faces (the demo may run offline): condensed numerals and the
// LED wordmark/clock face; CJK text uses the system stack
import "@fontsource/barlow-condensed/latin-500.css";
import "@fontsource/barlow-condensed/latin-700.css";
import "@fontsource/barlow-condensed/latin-800.css";
import "@fontsource/share-tech-mono/latin-400.css";
import "./styles/tokens.css";
import "./styles/base.css";
import "./styles/components.css";
import "./styles/primitives.css";
import "./styles/glass.css";
import "./styles/surface.css";
import "./styles/figure.css";
import "./styles/layout.css";
import "./styles/charts.css";
import "./styles/analysis.css";
import "./styles/coach-chat.css";

/** Signed-out visitors always land on /login; the token lives in memory only,
 *  so a refresh legitimately sends them back there (REQ-AUTH-006). */
function RequireAuth({ children }: { children: React.ReactNode }) {
  const { auth } = useAuth();
  if (!auth) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

/** REQ-AUTH-007: the coach workspace implies a head_coach role, which cannot
 *  be entered until MFA has been satisfied in this session. */
function RequireCoach({ children }: { children: React.ReactNode }) {
  const { auth } = useAuth();
  if (!auth) return <Navigate to="/login" replace />;
  if (!auth.actor.mfaSatisfied) return <Navigate to="/app" replace />;
  return <>{children}</>;
}

function AppRoutes() {
  const { auth } = useAuth();

  // One health-coach conversation for the whole session, shared by the
  // drawer and the 健康教練 page of both workspaces. It sits above the two
  // workspace shells (each its own route element) so switching 選手／教練
  // keeps it; keyed on the user so signing out ends it.
  return (
    <CoachChatProvider key={auth?.actor.userId ?? "signed-out"}>
    <Routes>
      <Route
        path="/login"
        element={auth ? <Navigate to="/app" replace /> : <LoginScreen />}
      />

      <Route
        path="/app"
        element={
          <RequireAuth>
            <AppShell workspace="athlete" />
          </RequireAuth>
        }
      >
        <Route index element={<DashboardScreen />} />
        <Route path="run" element={<LiveRunScreen />} />
        <Route path="log" element={<LogWorkoutScreen />} />
        <Route path="history" element={<HistoryScreen />} />
        <Route path="plan" element={<CoachPlanScreen />} />
        <Route path="load" element={<TrainingLoadScreen />} />
        <Route path="body" element={<BodyStatusScreen />} />
        <Route path="method" element={<MethodScreen />} />
        <Route path="team" element={<TeamScreen />} />
        <Route path="messages" element={null} />
        <Route path="coach-chat" element={<CoachChatScreen />} />
        <Route path="settings" element={<SettingsLayout />}>
          <Route index element={<Navigate to="profile" replace />} />
          <Route path="profile" element={<ProfileSettings />} />
          <Route path="security" element={<SecuritySettings />} />
          <Route path="privacy" element={<PrivacySettings />} />
          <Route path="integrations" element={<IntegrationSettings />} />
        </Route>
      </Route>

      <Route
        path="/coach"
        element={
          <RequireCoach>
            <AppShell workspace="coach" />
          </RequireCoach>
        }
      >
        <Route index element={<TeamOverviewScreen />} />
        <Route path="athletes/:athleteId" element={<AthleteDetailScreen />} />
        <Route path="review" element={<ScheduleReviewScreen />} />
        <Route path="assignments" element={<AssignmentsScreen />} />
        <Route path="messages" element={null} />
        <Route path="coach-chat" element={<CoachChatScreen />} />
      </Route>

      <Route path="*" element={<Navigate to={auth ? "/app" : "/login"} replace />} />
    </Routes>
    </CoachChatProvider>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <LocaleProvider>
        <ToastProvider>
          <AuthProvider>
            <WorkspaceProvider>
              <LiveRunProvider>
                <AppRoutes />
                <ToastHost />
              </LiveRunProvider>
            </WorkspaceProvider>
          </AuthProvider>
        </ToastProvider>
      </LocaleProvider>
    </BrowserRouter>
  );
}
