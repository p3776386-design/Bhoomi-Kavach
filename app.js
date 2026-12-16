/* Bhoomi Kavach - shared frontend behaviour (theme toggle) */
// Light / dark theme toggle, saved per browser.
(function () {
  var toggle = document.getElementById('themeToggle');
  if (!toggle) return;
  var saved = localStorage.getItem('bk-theme') || 'light';
  document.documentElement.setAttribute('data-theme', saved);
  function icon(theme) {
    toggle.innerHTML = theme === 'dark'
      ? '<i class="bi bi-sun"></i>' : '<i class="bi bi-moon-stars"></i>';
  }
  icon(saved);
  toggle.addEventListener('click', function () {
    var next = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', next);
    localStorage.setItem('bk-theme', next);
    icon(next);
  });
})();
