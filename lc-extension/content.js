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

function getSubmissionUrl() {
  // Extract submission URL from the current page
  // LeetCode submission URLs follow pattern: /submissions/detail/[id]/
  const currentUrl = window.location.href;

  // If already on submission detail page
  if (currentUrl.includes('/submissions/detail/')) {
    return currentUrl;
  }

  // Try to find the submission link in the page
  const submissionLink = document.querySelector('a[href*="/submissions/detail/"]');
  if (submissionLink) {
    return submissionLink.href;
  }

  // Fallback: construct from problem URL
  return currentUrl;
}

async function getUserId() {
  // Get or create a unique user ID for this extension installation
  return new Promise((resolve) => {
    chrome.storage.local.get(['userId'], (result) => {
      if (result.userId) {
        resolve(result.userId);
      } else {
        // Generate new user ID
        const newUserId = 'user_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9);
        chrome.storage.local.set({ userId: newUserId }, () => {
          resolve(newUserId);
        });
      }
    });
  });
}

async function handleAccepted() {
  const problemTitle =
    document
      .querySelector("div.text-title-large, h1, header a")
      ?.textContent?.trim() || document.title.replace(" - LeetCode", "");

  const codeEditor = document.querySelector(".view-lines");
  const code = codeEditor ? codeEditor.innerText : "Code not found";
  const timestamp = new Date().toISOString();
  const submissionUrl = getSubmissionUrl();

  console.log(`Accepted detected for: ${problemTitle}`);
  console.log(`Submission URL: ${submissionUrl}`);

  // Get user ID
  const userId = await getUserId();

  fetch("http://localhost:5000/api/new_submission", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-User-ID": userId
    },
    body: JSON.stringify({
      title: problemTitle,
      timestamp,
      code,
      submission_url: submissionUrl
    }),
  })
    .then((res) => {
      if (res.ok) {
        console.log("✅ Sent to backend! Status:", res.status);
        // Optional: Show success notification to user
      } else {
        console.error("❌ Backend error:", res.status);
      }
      return res.json();
    })
    .then((data) => console.log("Response:", data))
    .catch((err) => console.error("❌ Error sending:", err));
}

document.addEventListener("click", (e) => {
  const btn = e.target.closest("button");
  if (btn && btn.textContent.trim().toLowerCase() === "submit") {
    console.log(
      "⏳ Submission attempt detected. Watching for Accepted result..."
    );

    const observer = new MutationObserver(async () => {
      const acceptedEl = findAcceptedText();
      if (acceptedEl) {
        await handleAccepted();
        observer.disconnect();
      }
    });

    observer.observe(document, { childList: true, subtree: true });
  }
});
