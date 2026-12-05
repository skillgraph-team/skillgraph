/**
 * Shows a question bank text (backend/app/assessments/data/README.md): code between
 * single backticks becomes inline `<code>`, between triple backticks a `<pre>` block.
 * Everything else is plain text; line breaks are kept by the `quiz-text` class.
 * `inline` is for option labels, where a block can't go.
 */
interface Props {
  text: string;
  inline?: boolean;
}

export function QuizText({ text, inline = false }: Props) {
  const parts = inline ? [text] : text.split("```");
  return (
    <>
      {parts.map((part, index) =>
        index % 2 === 1 ? (
          <pre key={index} className="quiz-code" dir="ltr">
            <code>{part.replace(/^\n/, "").replace(/\n$/, "")}</code>
          </pre>
        ) : (
          <span key={index} className="quiz-text">
            {part.split("`").map((bit, i) => (i % 2 === 1 ? <code key={i}>{bit}</code> : bit))}
          </span>
        ),
      )}
    </>
  );
}
