
import { useEffect, useId, useState } from "react";
import mermaid from "mermaid";

mermaid.initialize({
  startOnLoad: false,
  securityLevel: "strict",
  theme: "base",
  themeVariables: {
    primaryColor: "#dbeafe",
    primaryTextColor: "#1e3a8a",
    primaryBorderColor: "#3b82f6",
    lineColor: "#64748b",
    secondaryColor: "#dcfce7",
    tertiaryColor: "#f3e8ff",
    fontFamily: "Inter, sans-serif",
  },
});

export default function MermaidDiagram({ chart }) {
  const generatedId = useId().replace(/:/g, "");
  const [svg, setSvg] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;

    async function renderChart() {
      if (!chart?.trim()) return;

      try {
        setError("");
        const { svg: renderedSvg } = await mermaid.render(
          `mermaid-${generatedId}`,
          chart.trim()
        );

        if (active) setSvg(renderedSvg);
      } catch {
        if (active) {
          setError("Unable to render this flowchart. The diagram syntax may be invalid.");
          setSvg("");
        }
      }
    }

    renderChart();

    return () => {
      active = false;
    };
  }, [chart, generatedId]);

  if (error) {
    return <p className="text-sm text-bad">{error}</p>;
  }

  if (!svg) {
    return <p className="text-sm text-muted">Rendering flowchart...</p>;
  }

  return (
    <div
      className="my-4 max-h-[65vh] overflow-x-auto rounded-xl border border-line bg-white p-4"
      aria-label="Generated project flowchart"
    >
      <div dangerouslySetInnerHTML={{ __html: svg }} />
    </div>
  );
}
