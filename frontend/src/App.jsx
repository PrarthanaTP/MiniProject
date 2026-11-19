import { Navigate, Route, Routes } from "react-router-dom";
import Home from "./pages/Home.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import Overview from "./pages/Overview.jsx";
import Files from "./pages/Files.jsx";
import Architecture from "./pages/Architecture.jsx";
import ReadingPath from "./pages/ReadingPath.jsx";
import Ask from "./pages/Ask.jsx";
import NotFound from "./pages/NotFound.jsx";

export default function App() {
  return (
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
  );
}
