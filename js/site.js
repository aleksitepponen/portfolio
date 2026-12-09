// Shared behaviour for every page: photo lightbox (mouse + keyboard).
(function () {
  var lightbox = document.getElementById('lightbox');
  if (!lightbox) return;
  var lightboxImg = document.getElementById('lightboxImg');
  var closeBtn = document.getElementById('lightboxClose');
  var opener = null;

  function openLightbox(img) {
    opener = img;
    lightboxImg.src = img.src;
    lightboxImg.alt = img.alt || '';
    lightbox.classList.add('open');
    closeBtn.focus();
  }

  function closeLightbox() {
    if (!lightbox.classList.contains('open')) return;
    lightbox.classList.remove('open');
    lightboxImg.src = 'data:,';
    if (opener) opener.focus();
    opener = null;
  }

  document.querySelectorAll('.project-photos img').forEach(function (img) {
    img.setAttribute('tabindex', '0');
    img.setAttribute('role', 'button');
    img.setAttribute('aria-label', 'Enlarge photo: ' + (img.alt || ''));
    img.addEventListener('click', function () { openLightbox(img); });
    img.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); openLightbox(img); }
    });
  });

  closeBtn.addEventListener('click', closeLightbox);
  lightbox.addEventListener('click', function (e) {
    if (e.target === lightbox) closeLightbox();
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') closeLightbox();
    // Only one focusable control while open: keep focus on it.
    if (e.key === 'Tab' && lightbox.classList.contains('open')) { e.preventDefault(); closeBtn.focus(); }
  });
})();
