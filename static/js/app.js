// Global UI Utilities

function showToast(message, type = 'info') {
    const toastId = 'toast-' + Date.now();
    const toastHtml = `<div id="${toastId}" class="toast ${type}">${message}</div>`;
    $('#toast-container').append(toastHtml);
    
    setTimeout(() => {
        $(`#${toastId}`).fadeOut(300, function() { $(this).remove(); });
    }, 3000);
}

function showLoader(text = 'Processing...', showProgress = false) {
    $('#loader-text').text(text);
    if(showProgress) {
        $('.progress-bar-container').show();
        $('#loader-progress').css('width', '0%');
    } else {
        $('.progress-bar-container').hide();
    }
    $('#loader-overlay').fadeIn();
}

function hideLoader() {
    $('#loader-overlay').fadeOut();
}

function simulateProgress(callback) {
    let progress = 0;
    const interval = setInterval(() => {
        progress += Math.random() * 20;
        if(progress > 100) progress = 100;
        $('#loader-progress').css('width', `${progress}%`);
        
        if(progress === 100) {
            clearInterval(interval);
            setTimeout(callback, 200);
        }
    }, 100);
}

function completeProgress(callback) {
    $('#loader-progress').animate({ width: '100%' }, 200, function() {
        setTimeout(() => {
            hideLoader();
            if (typeof callback === 'function') callback();
        }, 200);
    });
}

// Close modals when clicking outside
window.onclick = function(event) {
    if ($(event.target).hasClass('modal')) {
        $('.modal').fadeOut();
    }
}

