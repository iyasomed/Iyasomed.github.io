/* Blog listing: search and client-side pagination.
 * Keep this file independent from the page markup and shared site scripts.
 */
(function () {
  'use strict';

  var PAGE_SIZE = 100;
  var input = document.getElementById('article-search');
  var list = document.getElementById('articles');
  var count = document.getElementById('article-count');
  var empty = document.getElementById('article-empty');
  var pagination = document.getElementById('article-pagination');
  var backToTop = document.getElementById('backToTop');

  if (!input || !list || !count || !empty || !pagination) return;

  if (backToTop) {
    backToTop.addEventListener('click', function () {
      window.scrollTo({ top: 0, behavior: 'smooth' });
    });
  }

  var items = Array.prototype.slice.call(list.querySelectorAll('li'));
  var filteredItems = items.slice();
  var currentPage = getPageFromUrl();

  function getPageFromUrl() {
    var value = Number(new URLSearchParams(window.location.search).get('page'));
    return Number.isInteger(value) && value > 0 ? value : 1;
  }

  function setPageInUrl(page) {
    var url = new URL(window.location.href);
    if (page > 1) {
      url.searchParams.set('page', String(page));
    } else {
      url.searchParams.delete('page');
    }
    window.history.replaceState({}, '', url.pathname + url.search + url.hash);
  }

  function createButton(label, page, disabled, current) {
    var button = document.createElement('button');
    button.type = 'button';
    button.className = 'article-page-button';
    button.textContent = label;
    button.disabled = disabled;
    if (current) {
      button.classList.add('is-current');
      button.setAttribute('aria-current', 'page');
    }
    button.addEventListener('click', function () {
      currentPage = page;
      render();
      setPageInUrl(currentPage);
      list.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
    return button;
  }

  function renderPagination(totalPages) {
    pagination.textContent = '';
    pagination.hidden = false;

    pagination.appendChild(createButton('Previous', Math.max(1, currentPage - 1), currentPage === 1, false));

    for (var page = 1; page <= totalPages; page += 1) {
      pagination.appendChild(createButton(String(page), page, false, page === currentPage));
    }

    pagination.appendChild(createButton('Next', Math.min(totalPages, currentPage + 1), currentPage === totalPages, false));
    pagination.setAttribute('aria-label', 'Article pages');
  }

  function render() {
    var total = filteredItems.length;
    var totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
    currentPage = Math.min(Math.max(1, currentPage), totalPages);

    var start = (currentPage - 1) * PAGE_SIZE;
    var end = Math.min(start + PAGE_SIZE, total);

    items.forEach(function (item) {
      item.hidden = true;
    });
    filteredItems.slice(start, end).forEach(function (item) {
      item.hidden = false;
    });

    count.textContent = input.value.trim()
      ? total + ' matching articles · ' + items.length + ' total'
      : items.length + ' articles · ' + PAGE_SIZE + ' per page';

    empty.hidden = total !== 0;
    renderPagination(totalPages);
  }

  function updateSearch() {
    var query = input.value.trim().toLocaleLowerCase();
    filteredItems = items.filter(function (item) {
      return !query || item.textContent.toLocaleLowerCase().indexOf(query) !== -1;
    });
    currentPage = 1;
    render();
    setPageInUrl(currentPage);
  }

  input.addEventListener('input', updateSearch);
  render();
}());
