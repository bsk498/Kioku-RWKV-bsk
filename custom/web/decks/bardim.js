// The top bar's page under a sheet or a held deck's menu (deckmenu.py): as dark as the deck list's.
(function (shade) {
  var s = document.getElementById("kd-dim");
  if (!s) {
    s = document.createElement("style");
    s.id = "kd-dim";
    s.textContent = 'html::before{content:"";position:fixed;inset:0;z-index:300;pointer-events:none;background:#000;' +
                    "opacity:var(--kd-o,0);transition:opacity .22s ease}";
    document.head.appendChild(s);
  }
  requestAnimationFrame(function () { document.documentElement.style.setProperty("--kd-o", shade); });
})(__SHADE__);
