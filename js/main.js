const wideScreen = window.matchMedia('(min-width: 64rem)');

function setupNavigation() {
  const button = document.querySelector('.menu-toggle');
  const navigation = document.getElementById('primary-nav');

  function setExpanded(expanded) {
    button.setAttribute('aria-expanded', String(expanded));
    navigation.hidden = !expanded;
  }

  function syncLayout() {
    const focusInMenu = navigation.contains(document.activeElement);
    const focusOnButton = document.activeElement === button;

    if (wideScreen.matches) {
      setExpanded(true);
      if (focusOnButton) {
        (navigation.querySelector('[aria-current="page"]') || navigation.querySelector('a')).focus();
      }
      button.hidden = true;
      return;
    }

    button.hidden = false;
    if (focusInMenu) {
      button.focus();
    }
    setExpanded(false);
  }

  button.addEventListener('click', () => {
    setExpanded(navigation.hidden);
  });
  button.closest('header').addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && !wideScreen.matches && !navigation.hidden) {
      button.focus();
      setExpanded(false);
    }
  });
  wideScreen.addEventListener('change', syncLayout);
  syncLayout();
}

function setupCatalogFilters() {
  const panel = document.getElementById('catalog-filters');
  const form = document.getElementById('filter-form');
  const heading = document.getElementById('catalog-title');
  const count = document.getElementById('catalog-count');
  const emptyState = document.getElementById('catalog-empty');
  const price = document.getElementById('price-filter');
  const stock = document.getElementById('stock-filter');
  const cards = [...document.querySelectorAll('[data-price]')];

  function showMatchingCards(maxPrice, inStockOnly) {
    let visibleCount = 0;
    for (const card of cards) {
      const withinBudget = Number(card.dataset.price) <= maxPrice;
      const matchesStock = !inStockOnly || card.dataset.inStock === 'true';
      card.hidden = !(withinBudget && matchesStock);
      if (!card.hidden) {
        visibleCount += 1;
      }
    }

    count.textContent = 'Найдено товаров: ' + visibleCount;
    emptyState.hidden = visibleCount !== 0;
  }

  form.addEventListener('submit', (event) => {
    event.preventDefault();
    showMatchingCards(price.value === '' ? Infinity : price.valueAsNumber, stock.checked);
    if (!wideScreen.matches) {
      heading.focus();
      panel.open = false;
    }
  });

  form.addEventListener('reset', () => {
    if (emptyState.contains(document.activeElement)) {
      heading.focus();
    }
    showMatchingCards(Infinity, false);
  });

  // Ссылки категорий должны вести к карточке и после применения фильтра.
  for (const link of document.querySelectorAll('.catalog-sidebar nav a')) {
    const target = document.getElementById(link.hash.slice(1));
    link.addEventListener('click', () => {
      if (target.hidden) {
        form.reset();
      }
    });
  }

  panel.open = wideScreen.matches;
  panel.hidden = false;
}

function setupDialog() {
  const dialog = document.getElementById('info-dialog');
  if (typeof dialog.showModal !== 'function') {
    return;
  }

  let opener;
  for (const trigger of document.querySelectorAll('[data-open-dialog]')) {
    trigger.hidden = false;
    trigger.addEventListener('click', () => {
      opener = trigger;
      dialog.showModal();
    });
  }

  dialog.querySelector('[data-close-dialog]').addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => opener.focus());
}

function setupOrderProduct() {
  const select = document.getElementById('product');
  const product = new URLSearchParams(window.location.search).get('product');
  if ([...select.options].some((option) => option.value === product)) {
    select.value = product;
  }
}

function setupFeedback(form) {
  const status = document.getElementById('feedback-status');

  form.addEventListener('submit', (event) => {
    event.preventDefault();
    form.reset();
    status.textContent = 'Поля заполнены корректно. Проверка завершена.';
  });

  form.addEventListener('reset', () => {
    status.textContent = '';
  });
}

setupNavigation();
setupDialog();

if (document.getElementById('filter-form')) {
  setupCatalogFilters();
}

if (document.getElementById('product')) {
  setupOrderProduct();
}

const feedbackForm = document.getElementById('feedback-form');
if (feedbackForm) {
  setupFeedback(feedbackForm);
}
