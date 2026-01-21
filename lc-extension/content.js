console.log("content script loaded!");

function findAcceptedText() {
  const all = document.querySelectorAll("span, div, p");
  for (const el of all) {
    if (el.textContent?.trim() === "Accepted") {
      return el;
    }
  }
  return null;
}

function handleAccepted() {
  const problemTitle =
    document
      .querySelector("div.text-title-large, h1, header a")
      ?.textContent?.trim() || document.title.replace(" - LeetCode", "");

  const codeEditor = document.querySelector(".view-lines");
  const code = codeEditor ? codeEditor.innerText : "Code not found";
  const timestamp = new Date().toISOString();

  console.log(`Accepted detected for: ${problemTitle}`);

  fetch("https://68c57b068a70.ngrok-free.app/api/new_submission", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title: problemTitle, timestamp, code }),
  })
    .then((res) => console.log(" Sent to backend! Status:", res.status))
    .catch((err) => console.error(" Error sending:", err));
}

document.addEventListener("click", (e) => {
  const btn = e.target.closest("button");
  if (btn && btn.textContent.trim().toLowerCase() === "submit") {
    console.log(
      " Submission attempt detected. Watching for Accepted result..."
    );

    const observer = new MutationObserver(() => {
      const acceptedEl = findAcceptedText();
      if (acceptedEl) {
        handleAccepted();
        observer.disconnect();
      }
    });

    observer.observe(document, { childList: true, subtree: true });
  }
});
