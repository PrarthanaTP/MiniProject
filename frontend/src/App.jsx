
import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";

const Home = lazy(() => import("./pages/Home.jsx"));
const Dashboard = lazy(() => import("./pages/Dashboard.jsx"));
const Overview = lazy(() => import("./pages/Overview.jsx"));
const Files = lazy(() => import("./pages/Files.jsx"));
const Architecture = lazy(() => import("./pages/Architecture.jsx"));
const ReadingPath = lazy(() => import("./pages/ReadingPath.jsx"));
const Ask = lazy(() => import("./pages/Ask.jsx"));
const NotFound = lazy(() => import("./pages/NotFound.jsx"));

export default function App() {
  return (
    <Suspense fallback={<div className="p-6 text-center">Loading page...</div>}>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/r/:id" element={<Dashboard />}>
          <Route index element={<Navigate to="overview" replace />} />
          <Route path="overview" element={<Overview />} />
          <Route path="files" element={<Files />} />
          <Route path="architecture" element={<Architecture />} />
          <Route path="reading-path" element={<ReadingPath />} />
          <Route path="ask" element={<Ask />} />
        </Route>
        <Route path="*" element={<NotFound />} />
      </Routes>
    </Suspense>
  );
}
