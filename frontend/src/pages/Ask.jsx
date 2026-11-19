import { useParams } from "react-router-dom";
import ChatBot from "../components/ChatBot.jsx";

export default function Ask() {
  const { id } = useParams();
  return (
    <div className="max-w-3xl">
      <h1 className="mb-4 text-2xl font-semibold">Ask a question</h1>
      <ChatBot repoId={id} />
    </div>
  );
}
