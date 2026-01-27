// Backend URL - change this for production
const BACKEND_URL = "http://localhost:5000";

// Check connection status on popup load
document.addEventListener("DOMContentLoaded", async () => {
  const status = await checkConnectionStatus();
  updateUI(status);
});

// Handle Connect Notion button click
document.getElementById("connectNotion").addEventListener("click", async () => {
  document.getElementById("status").textContent = "Opening Notion authorization...";

  // Get or create user ID
  const userId = await getUserId();

  // Open OAuth flow in new tab
  chrome.tabs.create({
    url: `${BACKEND_URL}/api/notion/connect?user_id=${userId}`
  });

  // Update status
  document.getElementById("status").textContent = "Complete authorization in the new tab";
});

// Get or create user ID
async function getUserId() {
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

// Check if user is connected to Notion
async function checkConnectionStatus() {
  try {
    const userId = await getUserId();

    const response = await fetch(`${BACKEND_URL}/api/user/status`, {
      method: 'GET',
      headers: {
        'X-User-ID': userId
      }
    });

    if (response.ok) {
      const data = await response.json();
      return data.connected || false;
    }
  } catch (error) {
    console.error("Error checking status:", error);
  }

  return false;
}

// Update UI based on connection status
function updateUI(isConnected) {
  const button = document.getElementById("connectNotion");
  const status = document.getElementById("status");

  if (isConnected) {
    button.textContent = "✓ Connected to Notion";
    button.style.background = "#28a745";
    button.disabled = true;
    status.textContent = "Ready to track submissions!";
    status.style.color = "#28a745";
  } else {
    button.textContent = "Connect Notion";
    button.style.background = "#007bff";
    button.disabled = false;
    status.textContent = "Connect to start tracking";
    status.style.color = "#666";
  }
}
