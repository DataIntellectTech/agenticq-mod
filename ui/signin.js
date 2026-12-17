// the sign-in page: the theme the chat was left in, focus on the first empty field, one submit at a time
(() => {
  try { if (localStorage.getItem("qsp_chat_theme") === "light") document.documentElement.dataset.theme = "light"; } catch {}
  const user = document.getElementById("user");
  const pw = document.getElementById("password");
  (user.value ? pw : user).focus();
  // back to this page from the browser's history: the button works again
  window.addEventListener("pageshow", () => { const b = document.getElementById("submit"); b.disabled = false; b.textContent = "Sign in"; });
  document.querySelector("form").addEventListener("submit", () => {
    const b = document.getElementById("submit");
    b.disabled = true;
    b.textContent = "Signing in…";
  });
})();
