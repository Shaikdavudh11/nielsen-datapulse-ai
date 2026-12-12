"use client";

export default function GlobalError({
  retry,
}: {
  error: unknown;
  retry: () => void;
}) {
  return (
    <html lang="en">
      <body
        style={{
          fontFamily: "Arial, sans-serif",
          padding: "3rem",
          color: "#172c25",
          background: "#f7f9f8",
        }}
      >
        <main>
          <h1>The workspace couldn’t start.</h1>
          <p>Reload the application to try again.</p>
          <button
            onClick={retry}
            style={{ padding: "0.75rem 1rem", cursor: "pointer" }}
          >
            Reload workspace
          </button>
        </main>
      </body>
    </html>
  );
}
