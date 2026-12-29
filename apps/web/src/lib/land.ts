let landed: string | null = null;

export function land() {
  const { hash, href } = location;
  if (hash === "" || landed === href) {
    return;
  }
  landed = href;
  if (scrollY === 0) {
    document
      .querySelector(`#${CSS.escape(decodeURIComponent(hash.slice(1)))}`)
      ?.scrollIntoView();
  }
}
