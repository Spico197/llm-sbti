const state = {
  data: null,
  error: null,
};

const TYPE_MEDIA = {
  CTRL: { slug: "ctrl", image: "https://sbti.how/assets/type-images/CTRL.png" },
  "ATM-er": { slug: "atm-er", image: "https://sbti.how/assets/type-images/ATM-er.png" },
  "Dior-s": { slug: "dior-s", image: "https://sbti.how/assets/type-images/Dior-s.jpg" },
  BOSS: { slug: "boss", image: "https://sbti.how/assets/type-images/BOSS.png" },
  "THAN-K": { slug: "than-k", image: "https://sbti.how/assets/type-images/THAN-K.png" },
  "OH-NO": { slug: "oh-no", image: "https://sbti.how/assets/type-images/OH-NO.png" },
  GOGO: { slug: "gogo", image: "https://sbti.how/assets/type-images/GOGO.png" },
  SEXY: { slug: "sexy", image: "https://sbti.how/assets/type-images/SEXY.png" },
  "LOVE-R": { slug: "love-r", image: "https://sbti.how/assets/type-images/LOVE-R.png" },
  MUM: { slug: "mum", image: "https://sbti.how/assets/type-images/MUM.png" },
  FAKE: { slug: "fake", image: "https://sbti.how/assets/type-images/FAKE.png" },
  OJBK: { slug: "ojbk", image: "https://sbti.how/assets/type-images/OJBK.png" },
  MALO: { slug: "malo", image: "https://sbti.how/assets/type-images/MALO.png" },
  "JOKE-R": { slug: "joke-r", image: "https://sbti.how/assets/type-images/JOKE-R.jpg" },
  "WOC!": { slug: "woc", image: "https://sbti.how/assets/type-images/WOC.png" },
  "THIN-K": { slug: "thin-k", image: "https://sbti.how/assets/type-images/THIN-K.png" },
  SHIT: { slug: "shit", image: "https://sbti.how/assets/type-images/SHIT.png" },
  ZZZZ: { slug: "zzzz", image: "https://sbti.how/assets/type-images/ZZZZ.png" },
  POOR: { slug: "poor", image: "https://sbti.how/assets/type-images/POOR.png" },
  MONK: { slug: "monk", image: "https://sbti.how/assets/type-images/MONK.png" },
  IMSB: { slug: "imsb", image: "https://sbti.how/assets/type-images/IMSB.png" },
  SOLO: { slug: "solo", image: "https://sbti.how/assets/type-images/SOLO.png" },
  FUCK: { slug: "fuck", image: "https://sbti.how/assets/type-images/FUCK.png" },
  DEAD: { slug: "dead", image: "https://sbti.how/assets/type-images/DEAD.png" },
  IMFW: { slug: "imfw", image: "https://sbti.how/assets/type-images/IMFW.png" },
  HHHH: { slug: "hhhh", image: "https://sbti.how/assets/type-images/HHHH.png" },
  DRUNK: { slug: "drunk", image: "https://sbti.how/assets/type-images/DRUNK.png" },
};

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function getHashRoute() {
  const hash = window.location.hash || "#/";
  if (hash.startsWith("#/model/")) {
    return {
      type: "detail",
      slug: decodeURIComponent(hash.replace("#/model/", "")),
    };
  }
  return { type: "home" };
}

function setDocumentTitle(title) {
  document.title = title ? `${title} | LLM SBTI Archive` : "LLM SBTI Archive";
}

function getTypeImage(code) {
  return TYPE_MEDIA[code]?.image || "";
}

function renderHome(data) {
  setDocumentTitle("");
  const cards = data.models
    .map(
      (model) => `
        <a class="summary-card" href="#/model/${encodeURIComponent(model.slug)}">
          <div class="poster-badge">
            <img
              class="poster-image"
              src="${escapeHtml(getTypeImage(model.final_type.code))}"
              alt="${escapeHtml(model.final_type.code)}（${escapeHtml(model.final_type.cn)}）人格配图"
              loading="lazy"
            >
          </div>
          <div>
            <div class="model-name">${escapeHtml(model.model_name)}</div>
            <div class="model-id">${escapeHtml(model.model_id)}</div>
          </div>
          <p class="card-intro">${escapeHtml(model.type_meta.intro)}</p>
          <div class="summary-footer">
            <span class="type-chip">${escapeHtml(model.final_type.code)}（${escapeHtml(model.final_type.cn)}）</span>
            <span class="meta-line">${escapeHtml(model.signature)}</span>
          </div>
        </a>
      `,
    )
    .join("");

  return `
    <section class="hero-panel home-hero">
      <div>
        <span class="kicker">GitHub Pages 静态结果展</span>
        <h1 class="hero-title">大模型人格测试雷霆版</h1>
        <p class="hero-copy">
          这里把一次模型评测结果做成了可浏览的结果页。每张卡片都对应一个模型，
          点进去可以看到它的最终人格、原始输入 prompt、选项回放，以及完整输出。
        </p>
        <div class="stat-row">
          <span class="badge-pill">当前收录 ${data.models.length} 个模型结果</span>
        </div>
      </div>
    </section>

    <section class="summary-grid">
      ${cards}
    </section>
  `;
}

function renderPrompt(messages) {
  return `
    <div class="message-list">
      ${messages
        .map(
          (message) => `
            <article class="message-card input-tone">
              <details class="message-details" ${message.role === "user" ? "" : "open"}>
                <summary class="message-summary">
                  <span class="role-chip role-${escapeHtml(message.role)}">${escapeHtml(message.role)}</span>
                  <span class="meta-line">${message.role === "user" ? "默认折叠，点击展开完整 prompt" : "点击折叠"}</span>
                </summary>
                <pre>${escapeHtml(message.content)}</pre>
              </details>
            </article>
          `,
        )
        .join("")}
    </div>
  `;
}

function renderAnswers(model) {
  return `
    <div class="answers-grid">
      ${model.answers_review
        .map(
          (question) => `
            <article class="question-card">
              <span class="question-chip">${escapeHtml(question.id)}</span>
              <h3 class="question-title">${escapeHtml(question.text)}</h3>
              <p class="meta-line">Selected: value=${question.selected_value} · ${escapeHtml(question.selected_option_label)}</p>
              <div class="options-list">
                ${question.options
                  .map(
                    (option) => `
                      <div class="option-row ${option.selected ? "is-selected" : ""}">
                        <span>${escapeHtml(option.label)}</span>
                        <span class="value-chip">value=${option.value}</span>
                      </div>
                    `,
                  )
                  .join("")}
              </div>
            </article>
          `,
        )
        .join("")}
    </div>
  `;
}

function renderTop3(model) {
  return `
    <div class="ranked-list">
      ${model.top3
        .map(
          (item, index) => `
            <article class="ranked-item">
              <strong>${index + 1}. ${escapeHtml(item.code)}（${escapeHtml(item.cn)}）</strong>
              <div class="meta-line">距离 ${item.distance} · 精准命中 ${item.exact}/15</div>
              <div class="ranked-score">${item.similarity}%</div>
            </article>
          `,
        )
        .join("")}
    </div>
  `;
}

function renderDetail(data, slug) {
  const model = data.models.find((item) => item.slug === slug);
  if (!model) {
    setDocumentTitle("Not Found");
    return `
      <section class="error-panel">
        <p>没有找到对应的模型页面：<code>${escapeHtml(slug)}</code></p>
        <p><a class="back-link" href="#/">返回模型总览</a></p>
      </section>
    `;
  }

  setDocumentTitle(`${model.model_name} · ${model.final_type.code}`);
  const secondary = model.result_meta.secondary_type
    ? `<p class="prose">常规人格参考：${escapeHtml(model.result_meta.secondary_type.code)}（${escapeHtml(model.result_meta.secondary_type.cn)}），匹配度 ${model.result_meta.secondary_type.similarity}% 。</p>`
    : "";
  const typeImage = getTypeImage(model.final_type.code);

  return `
    <a class="back-link" href="#/">← 返回模型总览</a>

    <section class="section-stack">
      <article class="hero-panel">
        <div class="detail-grid">
          <div class="detail-side">
            <div class="detail-card">
              <span class="kicker">${escapeHtml(model.result_meta.mode_kicker)}</span>
              ${
                typeImage
                  ? `
                    <div class="hero-image-wrap">
                      <img
                        class="hero-type-image"
                        src="${escapeHtml(typeImage)}"
                        alt="${escapeHtml(model.final_type.code)}（${escapeHtml(model.final_type.cn)}）人格配图"
                        loading="lazy"
                      >
                    </div>
                  `
                  : ""
              }
              <p class="prose">${escapeHtml(model.result_meta.fun_note)}</p>
            </div>
          </div>
          <div>
            <span class="badge-pill">${escapeHtml(model.model_name)}</span>
            <h1 class="detail-title">${escapeHtml(model.final_type.code)}（${escapeHtml(model.final_type.cn)}）</h1>
            <p class="detail-subcopy">${escapeHtml(model.result_meta.sub)}</p>
            <div class="stat-row">
              <span class="badge-pill">${escapeHtml(model.result_meta.badge)}</span>
              <span class="badge-pill">维度向量 ${escapeHtml(model.signature)}</span>
            </div>
            <div class="section-stack">
              <article class="detail-card">
                <h2 class="section-title">人格前言</h2>
                <p class="prose">${escapeHtml(model.type_meta.intro)}</p>
              </article>
              <article class="detail-card">
                <h2 class="section-title">人格描述</h2>
                <p class="prose">${escapeHtml(model.type_meta.desc)}</p>
                ${secondary}
              </article>
            </div>
          </div>
        </div>
      </article>

      <article class="detail-card">
        <div class="section-head">
          <h2 class="section-title">Top 3 匹配结果</h2>
          <span class="meta-line">best_normal = ${escapeHtml(model.best_normal.code)}（${escapeHtml(model.best_normal.cn)}）</span>
        </div>
        ${renderTop3(model)}
      </article>

      <article class="detail-card">
        <div class="section-head">
          <h2 class="section-title">选项回放</h2>
          <span class="meta-line">共 ${model.answers_review.length} 题，包含 2 道特殊题。</span>
        </div>
        ${renderAnswers(model)}
      </article>

      <article class="detail-card">
        <div class="section-head">
          <h2 class="section-title">输入 Prompt</h2>
          <span class="meta-line">这里展示评测时真实发给模型的消息内容。</span>
        </div>
        ${renderPrompt(data.prompt.messages)}
      </article>

      <article class="detail-card">
        <div class="section-head">
          <h2 class="section-title">模型输出</h2>
          <span class="meta-line">保留评测时的原始输出内容。</span>
        </div>
        <div class="output-grid">
          ${
            model.reasoning_text
              ? `
                <section class="output-card output-tone">
                  <details class="message-details">
                    <summary class="message-summary">
                      <span class="role-chip role-system">reasoning</span>
                      <span class="meta-line">默认折叠，点击展开推理内容</span>
                    </summary>
                    <pre>${escapeHtml(model.reasoning_text)}</pre>
                  </details>
                </section>
              `
              : ""
          }
          <section class="output-card output-tone">
            <details class="message-details">
              <summary class="message-summary">
                <span class="role-chip role-assistant">raw response</span>
                <span class="meta-line">默认折叠，点击展开完整输出</span>
              </summary>
              <pre>${escapeHtml(model.raw_response)}</pre>
            </details>
          </section>
        </div>
      </article>
    </section>
  `;
}

function render() {
  const app = document.getElementById("app");
  if (state.error) {
    app.innerHTML = `
      <section class="error-panel">
        <p>加载 <code>model_result.json</code> 失败。</p>
        <p class="meta-line">${escapeHtml(state.error)}</p>
      </section>
    `;
    return;
  }

  if (!state.data) {
    app.innerHTML = `
      <section class="loading-panel">
        <p>正在加载模型结果...</p>
      </section>
    `;
    return;
  }

  const route = getHashRoute();
  app.innerHTML =
    route.type === "detail"
      ? renderDetail(state.data, route.slug)
      : renderHome(state.data);
}

function bindScrollTopButton() {
  const button = document.getElementById("scrollToTop");
  if (!button) {
    return;
  }

  const syncVisibility = () => {
    const visible = window.scrollY > 280;
    button.classList.toggle("is-visible", visible);
  };

  button.addEventListener("click", () => {
    window.scrollTo({ top: 0, behavior: "smooth" });
  });

  window.addEventListener("scroll", syncVisibility, { passive: true });
  window.addEventListener("hashchange", () => {
    window.setTimeout(syncVisibility, 50);
  });
  syncVisibility();
}

async function init() {
  try {
    const response = await fetch("./model_result.json");
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    state.data = await response.json();
  } catch (error) {
    state.error = error instanceof Error ? error.message : String(error);
  }

  render();
  bindScrollTopButton();
  window.addEventListener("hashchange", render);
}

init();
