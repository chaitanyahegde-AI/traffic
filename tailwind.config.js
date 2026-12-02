/** Tailwind config. Only needed if you change Tailwind classes in templates/ or static/js/.
 *  Rebuild with:  npx tailwindcss@3 -i static/src/input.css -o static/css/tailwind.css --minify */
module.exports = {
  content: ["./templates/**/*.html", "./static/js/**/*.js"],
  theme: { extend: {} },
  plugins: [],
};
