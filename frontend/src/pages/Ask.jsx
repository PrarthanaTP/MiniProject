
import { useParams } from "react-router-dom";
import ChatBot from "../components/ChatBot.jsx";

export default function Ask() {
  const { id } = useParams();

  return (
    <div className="flex h-full min-h-0 w-full flex-col">
      <h1 className="mb-4 shrink-0 text-2xl font-semibold">
        Ask a question
      </h1>
      <div className="min-h-0 flex-1">
        <ChatBot repoId={id} />
      </div>
    </div>
  );
}
