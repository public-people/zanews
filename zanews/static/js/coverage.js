(() => {
    "use strict";

    const status = document.querySelector("[data-chart-status]");
    if (!window.d3) {
        status.textContent = "D3 could not be loaded.";
        return;
    }

    const MONTH_KEY = d3.timeFormat("%Y-%m");
    const PARSE_MONTH = d3.timeParse("%Y-%m");
    const SHORT_MONTH = d3.timeFormat("%b");
    const FULL_MONTH = d3.timeFormat("%B %Y");
    const FORMAT_NUMBER = d3.format(",");
    const CHART_HEIGHT = 76;
    const MONTH_WIDTH = 14;
    const MONTH_GAP = 1;

    const scroller = document.querySelector("[data-chart-scroll]");
    const canvas = document.querySelector("[data-chart-canvas]");
    const rowsElement = document.querySelector("[data-publication-rows]");
    const yearAxis = document.querySelector("[data-year-axis]");
    const monthAxis = document.querySelector("[data-month-axis]");
    const sourceLabel = document.querySelector("[data-source-label]");
    const earlierButton = document.querySelector("[data-scroll-earlier]");
    const latestButton = document.querySelector("[data-scroll-latest]");

    let tooltip;
    let activeMonth = null;

    function rowId(publication) {
        return `publication-${publication.slug.replace(/[^a-zA-Z0-9_-]/g, "-")}`;
    }

    function normalizeDataset(data) {
        if (!data || !Array.isArray(data.publications)) {
            throw new Error("The coverage data has no publications array.");
        }

        const publications = data.publications.map((publication) => {
            const counts = {};
            Object.entries(publication.counts || {}).forEach(([key, value]) => {
                const count = Number(value);
                if (PARSE_MONTH(key) && Number.isFinite(count) && count >= 0) {
                    counts[key] = count;
                }
            });
            return { name: publication.name, slug: publication.slug, counts };
        }).filter((publication) => publication.name && publication.slug && Object.keys(publication.counts).length);

        publications.sort((a, b) => d3.ascending(a.name, b.name));

        const countLabel = Number.isFinite(data.articleCount) ? ` · ${FORMAT_NUMBER(data.articleCount)} articles` : "";
        return {
            sourceLabel: `${data.source || "Coverage data"}${countLabel}`,
            publications,
        };
    }

    function loadDataset() {
        const dataElement = document.getElementById("coverage-data");
        if (!dataElement) throw new Error("The page has no embedded coverage data.");
        try {
            return normalizeDataset(JSON.parse(dataElement.textContent));
        } catch (error) {
            throw new Error(`Invalid embedded coverage data: ${error.message}`);
        }
    }

    function scaleLabel(value) {
        return Number.isInteger(value) ? String(value) : value.toFixed(1);
    }

    function render(dataset) {
        d3.select(rowsElement).selectAll("*").remove();
        d3.select(yearAxis).selectAll("*").remove();
        d3.select(monthAxis).selectAll("*").remove();
        if (!dataset.publications.length) {
            canvas.style.setProperty("--timeline-width", "0px");
            sourceLabel.textContent = "No article data available";
            status.textContent = "";
            hideTooltip();
            updateButtons();
            return;
        }

        const availableKeys = Array.from(new Set(
            dataset.publications.flatMap((publication) => Object.keys(publication.counts)),
        )).sort();
        const firstMonth = PARSE_MONTH(availableKeys[0]);
        const lastMonth = PARSE_MONTH(availableKeys[availableKeys.length - 1]);
        const months = d3.timeMonth.range(
            d3.timeMonth.floor(firstMonth),
            d3.timeMonth.offset(d3.timeMonth.floor(lastMonth), 1),
        );
        const monthKeys = months.map(MONTH_KEY);
        const timelineWidth = monthKeys.length * MONTH_WIDTH + (monthKeys.length - 1) * MONTH_GAP;
        const x = d3.scaleBand()
            .domain(monthKeys)
            .range([0, timelineWidth])
            .paddingInner(MONTH_GAP / (MONTH_WIDTH + MONTH_GAP));

        dataset.publications.forEach((publication) => {
            const publicationKeys = Object.keys(publication.counts).sort();
            const firstKey = publicationKeys[0];
            const lastKey = publicationKeys[publicationKeys.length - 1];
            publication.firstKey = firstKey;
            publication.values = months.map((month, index) => {
                const key = monthKeys[index];
                const withinPublicationRange = key >= firstKey && key <= lastKey;
                return {
                    key,
                    month,
                    count: withinPublicationRange ? (publication.counts[key] ?? 0) : null,
                    publicationName: publication.name,
                    publicationSlug: publication.slug,
                };
            });

            const maximum = d3.max(publication.values, (value) => value.count ?? 0);
            const y = d3.scaleLinear()
                .domain([0, Math.max(1, maximum)])
                .nice()
                .range([0, CHART_HEIGHT]);
            publication.scaleMax = y.domain()[1];
            publication.values.forEach((value) => {
                value.barHeight = value.count === null ? 0 : y(value.count);
            });
        });

        canvas.style.setProperty("--timeline-width", `${timelineWidth}px`);
        sourceLabel.textContent = `${dataset.sourceLabel} · ${FULL_MONTH(months[0])}–${FULL_MONTH(months[months.length - 1])}`;
        status.textContent = "";
        hideTooltip();

        const years = Array.from(new Set(months.map((month) => month.getFullYear()))).map((year) => ({
            year,
            months: months.filter((month) => month.getFullYear() === year),
        }));

        d3.select(yearAxis).selectAll("span")
            .data(years)
            .join("span")
            .attr("class", "year-label")
            .style("left", (year) => `${x(MONTH_KEY(year.months[0]))}px`)
            .style("width", (year) => `${year.months.length * x.step() - MONTH_GAP}px`)
            .text((year) => year.year);

        d3.select(monthAxis).selectAll("span")
            .data(months)
            .join("span")
            .style("left", (month) => `${x(MONTH_KEY(month))}px`)
            .style("width", `${x.bandwidth()}px`)
            .text((month) => month.getMonth() % 3 === 0 ? SHORT_MONTH(month) : "");

        const rows = d3.select(rowsElement).selectAll("section.publication-row")
            .data(dataset.publications, (publication) => publication.slug)
            .join("section")
            .attr("class", "publication-row")
            .attr("aria-labelledby", rowId);

        rows.selectAll("div.publication-label")
            .data((publication) => [publication])
            .join("div")
            .attr("class", "publication-label")
            .each(function (publication) {
                const label = d3.select(this);
                label.selectAll("h3")
                    .data([publication])
                    .join("h3")
                    .attr("id", rowId)
                    .text((item) => item.name);
                label.selectAll("span")
                    .data([publication])
                    .join("span")
                    .text((item) => `Data from ${item.firstKey.slice(0, 4)}`);
            });

        rows.selectAll("div.y-scale")
            .data((publication) => [publication])
            .join("div")
            .attr("class", "y-scale")
            .attr("aria-hidden", "true")
            .each(function (publication) {
                d3.select(this).selectAll("span")
                    .data([publication.scaleMax, publication.scaleMax / 2, 0])
                    .join("span")
                    .text(scaleLabel);
            });

        const monthContainers = rows.selectAll("div.months")
            .data((publication) => [publication])
            .join("div")
            .attr("class", "months")
            .attr("role", "group")
            .attr("aria-label", (publication) => `${publication.name} monthly article counts`)
            .style("width", `${timelineWidth}px`);

        const cells = monthContainers.selectAll("div.month")
            .data((publication) => publication.values)
            .join("div")
            .attr("class", (value) => `month${value.count === null ? " no-data" : ""}`)
            .attr("data-value", (value) => value.count === null ? null : value.count)
            .attr("role", "img")
            .attr("aria-label", (value) => {
                const count = value.count === null ? "no data" : `${FORMAT_NUMBER(value.count)} ${value.count === 1 ? "article" : "articles"}`;
                return `${FULL_MONTH(value.month)}: ${count}`;
            })
            .attr("tabindex", (value) => value.count === null ? null : -1)
            .style("left", (value) => `${x(value.key)}px`)
            .style("width", `${x.bandwidth()}px`);

        cells.selectAll("span.bar")
            .data((value) => value.count === null ? [] : [value])
            .join("span")
            .attr("class", "bar")
            .attr("aria-hidden", "true")
            .style("height", (value) => `${value.count === 0 ? 2 : Math.max(1, value.barHeight)}px`);

        // One tab stop per publication; arrow keys move between its available months.
        monthContainers.each(function () {
            const available = Array.from(this.querySelectorAll(".month[data-value]"));
            if (available.length) available[available.length - 1].setAttribute("tabindex", "0");
        });

        // The timeline runs left (oldest) to right (newest), so open at the right edge.
        scroller.scrollLeft = maximumScroll();
        updateButtons();
    }

    function maximumScroll() {
        return Math.max(0, scroller.scrollWidth - scroller.clientWidth);
    }

    function updateButtons() {
        earlierButton.disabled = scroller.scrollLeft <= 0;
        latestButton.disabled = scroller.scrollLeft >= maximumScroll() - 1;
    }

    function scrollBehavior() {
        return window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth";
    }

    function hideTooltip() {
        if (activeMonth) {
            activeMonth.classList.remove("is-active");
            activeMonth.removeAttribute("aria-describedby");
            activeMonth = null;
        }
        if (tooltip) {
            tooltip.style("display", "none").attr("aria-hidden", "true");
        }
    }

    function positionTooltip(event) {
        if (!activeMonth) return;
        const anchor = activeMonth.getBoundingClientRect();
        const fromPointer = event && event.type.startsWith("pointer");
        const tooltipNode = tooltip.style("visibility", "hidden").node();
        const rectangle = tooltipNode.getBoundingClientRect();
        const offset = 14;
        const padding = 8;

        let left = fromPointer ? event.clientX + offset : anchor.left + anchor.width / 2 - rectangle.width / 2;
        let top = fromPointer ? event.clientY + offset : anchor.top - rectangle.height - offset;

        if (fromPointer && left + rectangle.width > window.innerWidth - padding) {
            left = event.clientX - rectangle.width - offset;
        }
        if (fromPointer && top + rectangle.height > window.innerHeight - padding) {
            top = event.clientY - rectangle.height - offset;
        }

        left = Math.max(padding, Math.min(left, window.innerWidth - rectangle.width - padding));
        top = Math.max(padding, Math.min(top, window.innerHeight - rectangle.height - padding));
        tooltip
            .style("left", `${Math.round(left)}px`)
            .style("top", `${Math.round(top)}px`)
            .style("visibility", "visible");
    }

    function showTooltip(month, event) {
        if (activeMonth === month) {
            positionTooltip(event);
            return;
        }
        hideTooltip();
        activeMonth = month;
        month.classList.add("is-active");
        month.setAttribute("aria-describedby", "coverage-tooltip");

        const value = d3.select(month).datum();
        tooltip.selectAll("*").remove();
        tooltip.append("span").attr("class", "tooltip-publication").text(value.publicationName);
        tooltip.append("span").attr("class", "tooltip-date").text(FULL_MONTH(value.month));
        tooltip.append("strong")
            .attr("class", "tooltip-value")
            .text(`${FORMAT_NUMBER(value.count)} ${value.count === 1 ? "article" : "articles"}`);
        tooltip.style("display", "block").attr("aria-hidden", "false");
        positionTooltip(event);
    }

    function handleKeyboard(event) {
        const month = event.target.closest(".month[data-value]");
        if (!month || !rowsElement.contains(month)) return;
        const available = Array.from(month.parentNode.querySelectorAll(".month[data-value]"));
        const index = available.indexOf(month);
        let next;

        if (event.key === "ArrowLeft") next = available[index - 1];
        if (event.key === "ArrowRight") next = available[index + 1];
        if (event.key === "Home") next = available[0];
        if (event.key === "End") next = available[available.length - 1];
        if (!next) return;

        event.preventDefault();
        available.forEach((item) => item.setAttribute("tabindex", "-1"));
        next.setAttribute("tabindex", "0");
        next.focus();
    }

    function setupTooltip() {
        tooltip = d3.select("body").append("div")
            .attr("id", "coverage-tooltip")
            .attr("class", "coverage-tooltip")
            .attr("role", "tooltip")
            .attr("aria-hidden", "true")
            .style("display", "none");

        rowsElement.addEventListener("pointerover", (event) => {
            const month = event.target.closest(".month[data-value]");
            if (!month || !rowsElement.contains(month)) return;
            if (event.relatedTarget && month.contains(event.relatedTarget)) return;
            showTooltip(month, event);
        });
        rowsElement.addEventListener("pointermove", (event) => {
            if (activeMonth) positionTooltip(event);
        });
        rowsElement.addEventListener("pointerout", (event) => {
            const month = event.target.closest(".month");
            if (!month || month !== activeMonth) return;
            if (event.relatedTarget && month.contains(event.relatedTarget)) return;
            hideTooltip();
        });
        rowsElement.addEventListener("focusin", (event) => {
            const month = event.target.closest(".month[data-value]");
            if (month && rowsElement.contains(month)) showTooltip(month);
        });
        rowsElement.addEventListener("focusout", (event) => {
            if (event.target === activeMonth) hideTooltip();
        });
        rowsElement.addEventListener("keydown", handleKeyboard);
        document.addEventListener("keydown", (event) => {
            if (event.key === "Escape") hideTooltip();
        });
    }

    function setupScrolling() {
        earlierButton.addEventListener("click", () => {
            scroller.scrollBy({
                left: -Math.max(200, scroller.clientWidth * 0.8),
                behavior: scrollBehavior(),
            });
        });
        latestButton.addEventListener("click", () => {
            scroller.scrollTo({ left: maximumScroll(), behavior: scrollBehavior() });
        });
        scroller.addEventListener("scroll", () => {
            hideTooltip();
            updateButtons();
        }, { passive: true });
        window.addEventListener("resize", () => {
            hideTooltip();
            updateButtons();
        });
    }

    function init() {
        setupTooltip();
        setupScrolling();
        try {
            render(loadDataset());
        } catch (error) {
            console.error(error);
            sourceLabel.textContent = "Coverage data could not be loaded";
            status.textContent = error.message;
            updateButtons();
        }
    }

    init();
})();
