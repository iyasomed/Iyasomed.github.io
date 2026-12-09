
const backToTop = document.getElementById('backToTop');
window.addEventListener('scroll', () => {
    backToTop.style.display = window.scrollY > 300 ? 'block' : 'none';
});


/* Shared article TOC: builds semantic anchor links from existing H2/H3 headings. */
(() => {
  const container = document.querySelector(".container");
  const article = container && container.querySelector(":scope > article");
  if (!container || !article || container.querySelector(".article-toc")) return;

  const headings = [...article.querySelectorAll("h2, h3")]
    .filter(heading => heading.textContent.trim());
  if (!headings.length) return;

  const usedIds = new Set([...article.querySelectorAll("[id]")].map(node => node.id));
  const slugify = text => text.toLowerCase()
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/&/g, " and ")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "") || "section";

  const toc = document.createElement("aside");
  toc.className = "article-toc";
  toc.setAttribute("aria-label", "Article table of contents");

  const details = document.createElement("details");
  details.className = "article-toc__details";
  details.open = !window.matchMedia("(max-width: 900px)").matches;

  const summary = document.createElement("summary");
  summary.className = "article-toc__title";
  summary.textContent = "On this page";

  const nav = document.createElement("nav");
  nav.setAttribute("aria-label", "Article sections");
  const list = document.createElement("ol");
  list.className = "article-toc__list";

  const links = [];
  headings.forEach(heading => {
    if (!heading.id) {
      const base = slugify(heading.textContent);
      let id = base;
      let suffix = 2;
      while (usedIds.has(id)) id = base + "-" + suffix++;
      heading.id = id;
      usedIds.add(id);
    }
    const item = document.createElement("li");
    item.className = "article-toc__item article-toc__item--h" + heading.tagName.slice(1);
    const link = document.createElement("a");
    link.href = "#" + heading.id;
    link.textContent = heading.textContent.trim();
    item.appendChild(link);
    list.appendChild(item);
    links.push(link);
  });

  nav.appendChild(list);
  details.append(summary, nav);
  toc.appendChild(details);
  container.insertBefore(toc, article);

  const mobile = window.matchMedia("(max-width: 900px)");
  const syncDisclosure = () => { details.open = !mobile.matches; };
  if (mobile.addEventListener) mobile.addEventListener("change", syncDisclosure);
  else mobile.addListener(syncDisclosure);

  if ("IntersectionObserver" in window) {
    const linkById = new Map(links.map(link => [decodeURIComponent(link.hash.slice(1)), link]));
    const observer = new IntersectionObserver(entries => {
      const visible = entries.filter(entry => entry.isIntersecting)
        .sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
      if (!visible.length) return;
      links.forEach(link => link.removeAttribute("aria-current"));
      const active = linkById.get(visible[0].target.id);
      if (active) active.setAttribute("aria-current", "location");
    }, { rootMargin: "-112px 0px -68% 0px", threshold: 0 });
    headings.forEach(heading => observer.observe(heading));
  }

  links.forEach(link => link.addEventListener("click", () => {
    if (mobile.matches) details.open = false;
  }));
})();
