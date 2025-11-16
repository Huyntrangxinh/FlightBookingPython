document.addEventListener('DOMContentLoaded', function() {
    // Enable tooltips
    var tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    var tooltipList = tooltipTriggerList.map(function(tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });
    
    // Enable datepickers
    const dateInputs = document.querySelectorAll('input[type="date"]');
    dateInputs.forEach(input => {
        if (input) {
            // Set min date to today
            const today = new Date().toISOString().split('T')[0];
            input.setAttribute('min', today);
        }
    });
    
    // Animate elements when they come into view
    const animateElements = document.querySelectorAll('.animate-in');
    if (animateElements.length > 0) {
        const observer = new IntersectionObserver((entries) => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    entry.target.classList.add('fade-in');
                    observer.unobserve(entry.target);
                }
            });
        });
        
        animateElements.forEach(element => {
            observer.observe(element);
        });
    }
    
    // Handle promotion code validation
    const promoInput = document.getElementById('promo_code');
    const validatePromoBtn = document.getElementById('validate-promo');
    
    if (promoInput && validatePromoBtn) {
        validatePromoBtn.addEventListener('click', function(e) {
            e.preventDefault();
            const promoCode = promoInput.value.trim();
            
            if (!promoCode) {
                showAlert('Please enter a promotion code.', 'warning');
                return;
            }
            
            // Validate promo code via API
            fetch(`/api/promotions/validate?code=${promoCode}`)
                .then(response => response.json())
                .then(data => {
                    if (data.valid) {
                        showAlert(data.message, 'success');
                        
                        // Update price if available
                        const priceElement = document.getElementById('total-price');
                        if (priceElement) {
                            const currentPrice = parseFloat(priceElement.getAttribute('data-price'));
                            const discountedPrice = currentPrice - (currentPrice * data.discount_percent / 100);
                            
                            priceElement.innerHTML = `
                                $${discountedPrice.toFixed(2)}
                                <small class="text-success">Discount applied: ${data.discount_percent}%</small>
                                <small class="text-decoration-line-through text-muted">$${currentPrice.toFixed(2)}</small>
                            `;
                        }
                    } else {
                        showAlert(data.message, 'danger');
                    }
                })
                .catch(error => {
                    console.error('Error:', error);
                    showAlert('An error occurred while validating the promotion code.', 'danger');
                });
        });
    }
    
    // Function to show alerts
    function showAlert(message, type) {
        const alertContainer = document.getElementById('alert-container');
        if (alertContainer) {
            const alert = document.createElement('div');
            alert.className = `alert alert-${type} alert-dismissible fade show`;
            alert.role = 'alert';
            alert.innerHTML = `
                ${message}
                <button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>
            `;
            
            alertContainer.appendChild(alert);
            
            // Remove alert after 5 seconds
            setTimeout(() => {
                alert.classList.remove('show');
                setTimeout(() => {
                    alertContainer.removeChild(alert);
                }, 300);
            }, 5000);
        }
    }
    
    // Handle Flight Search Form
    const searchForm = document.getElementById('flight-search-form');
    if (searchForm) {
        // Swap departure and arrival airports
        const swapBtn = document.getElementById('swap-airports');
        if (swapBtn) {
            swapBtn.addEventListener('click', function(e) {
                e.preventDefault();
                
                const departureSelect = document.getElementById('departure_airport');
                const arrivalSelect = document.getElementById('arrival_airport');
                
                const tempValue = departureSelect.value;
                departureSelect.value = arrivalSelect.value;
                arrivalSelect.value = tempValue;
            });
        }
        
        // Validate form before submission
        searchForm.addEventListener('submit', function(e) {
            const departureSelect = document.getElementById('departure_airport');
            const arrivalSelect = document.getElementById('arrival_airport');
            const departureDate = document.getElementById('departure_date');
            
            if (departureSelect.value === arrivalSelect.value) {
                e.preventDefault();
                showAlert('Departure and arrival airports cannot be the same.', 'danger');
            }
            
            if (!departureDate.value) {
                e.preventDefault();
                showAlert('Please select a departure date.', 'danger');
            }
        });
    }
    
    // Handle return date toggle in search form
    const tripTypeRadios = document.querySelectorAll('input[name="trip_type"]');
    const returnDateGroup = document.getElementById('return-date-group');
    
    if (tripTypeRadios.length > 0 && returnDateGroup) {
        tripTypeRadios.forEach(radio => {
            radio.addEventListener('change', function() {
                if (this.value === 'one_way') {
                    returnDateGroup.style.display = 'none';
                } else {
                    returnDateGroup.style.display = 'block';
                }
            });
        });
    }
    
    // Highlight current page in navigation
    const currentPath = window.location.pathname;
    const navLinks = document.querySelectorAll('.nav-link');
    
    navLinks.forEach(link => {
        const href = link.getAttribute('href');
        if (href === currentPath || (href !== '/' && currentPath.startsWith(href))) {
            link.classList.add('active');
        }
    });
});
