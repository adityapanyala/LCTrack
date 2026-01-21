document.getElementById("connectNotion").addEventListener("click", () => {
  chrome.tabs.create({ url: "http://localhost:5000/api/notion/connect" });
  document.getElementById("status").textContent = "Redirecting to Notion";
});
