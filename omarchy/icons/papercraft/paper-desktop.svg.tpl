<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512">
  <title>Paper</title>
  <desc>Paper's mark on its own, in the theme's colors, with a hard shadow.</desc>
  <defs>
    <linearGradient id="main" x1="0" y1="0" x2="1" y2="1">
      <stop stop-color="{{ icon_main }}"/>
      <stop offset="1" stop-color="{{ icon_main_end }}"/>
    </linearGradient>
    <path id="logo" fill-rule="evenodd" d="M161 119H393V288H161ZM119 161H288V393H119Z"/>
  </defs>
  <g transform="translate(256 256) scale(1.24) translate(-256 -256)">
    <use href="#logo" fill="{{ icon_shadow }}" transform="translate(0 8)"/>
    <use href="#logo" fill="url(#main)"/>
  </g>
</svg>
