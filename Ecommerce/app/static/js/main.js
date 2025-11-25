document.addEventListener("DOMContentLoaded", () => {
  initClipboardButtons();
  initPaymentPolling();
});

function initClipboardButtons() {
  const buttons = document.querySelectorAll("[data-copy-text]");
  buttons.forEach((button) => {
    const originalLabel = button.textContent;
    button.addEventListener("click", async () => {
      const payload = button.getAttribute("data-copy-text") || "";
      if (!payload) return;
      try {
        await navigator.clipboard.writeText(payload);
        button.textContent = "Copied!";
      } catch (error) {
        button.textContent = "Press Ctrl+C";
        const tempInput = document.createElement("input");
        tempInput.value = payload;
        document.body.appendChild(tempInput);
        tempInput.select();
        document.execCommand("copy");
        document.body.removeChild(tempInput);
      } finally {
        setTimeout(() => (button.textContent = originalLabel), 2000);
      }
    });
  });
}

function initPaymentPolling() {
  const tracker = document.querySelector("[data-payment-poll]");
  if (!tracker) return;

  const pollUrl = tracker.getAttribute("data-payment-poll");
  if (!pollUrl) return;

  const statusEl = tracker.querySelector("[data-payment-status]");
  const pollIntervalSeconds = parseInt(tracker.getAttribute("data-poll-interval") || "5", 10);
  const intervalMs = Math.max(pollIntervalSeconds * 1000, 3000);

  const setStatus = (message, variant = "muted") => {
    if (!statusEl) return;
    statusEl.textContent = message;
    statusEl.classList.remove("text-danger", "text-muted");
    statusEl.classList.add(variant === "error" ? "text-danger" : "text-muted");
  };

  const poll = async () => {
    try {
      const response = await fetch(pollUrl, {
        headers: { "X-Requested-With": "XMLHttpRequest" },
        credentials: "same-origin",
      });
      if (!response.ok) throw new Error("Failed to poll payment status.");
      const data = await response.json();
      if (data.status === "paid") {
        setStatus("Payment received! Redirecting…");
        clearInterval(timerId);
        const redirectUrl = data.redirect_url || window.location.href;
        setTimeout(() => {
          window.location.href = redirectUrl;
        }, 800);
        return;
      }
      if (data.status === "error") {
        setStatus(data.message || "Payment gateway error. Retrying…", "error");
        return;
      }
      setStatus("Waiting for the payment gateway to confirm your transfer…");
    } catch (error) {
      setStatus("Unable to contact the payment gateway. Retrying…", "error");
    }
  };

  const timerId = window.setInterval(poll, intervalMs);
  poll();
}

