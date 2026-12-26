document.addEventListener("click", function (e) {
  var b = e.target.closest("[data-copy]");
  if (!b) return;
  var url = b.getAttribute("data-copy");
  function done() { var t = b.textContent; b.textContent = "Link copied"; setTimeout(function () { b.textContent = t; }, 1600); }
  if (navigator.clipboard) navigator.clipboard.writeText(url).then(done, done); else done();
});
