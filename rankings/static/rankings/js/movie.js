const poster = document.querySelector(".movie-detail-poster img");
const content = document.querySelector(".movie-detail-content");

if (poster && content) {
    const updateContentHeight = () => {
        const posterHeight = poster.getBoundingClientRect().height;

        if (posterHeight > 0) {
            content.style.height = `${posterHeight}px`;
        }
    };

    const observer = new ResizeObserver(updateContentHeight);

    observer.observe(poster);
    updateContentHeight();
}