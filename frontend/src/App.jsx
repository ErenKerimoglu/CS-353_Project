import { Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import Page from "./components/Page";
import Spinner from "./components/Spinner";
import { homePathFor, useAuth } from "./auth/AuthContext";
import { allRoutes } from "./partsRegistry";

function Home() {
  const { user, loading } = useAuth();
  if (loading) return <Spinner />;
  return <Navigate to={homePathFor(user)} replace />;
}

function NotFound() {
  return (
    <Page title="Page not found">
      <p>This page does not exist (yet).</p>
    </Page>
  );
}

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<Home />} />
        {allRoutes.map((r) => (
          <Route key={r.path} path={r.path} element={r.element} />
        ))}
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
