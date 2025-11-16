document.addEventListener('DOMContentLoaded', function() {
    // Generate seat map
    const seatMap = document.getElementById('seat-map');
    
    if (seatMap) {
        const totalSeats = parseInt(seatMap.dataset.totalSeats, 10);
        const seatsPerRow = parseInt(seatMap.dataset.seatsPerRow, 10);
        const bookedSeats = JSON.parse(seatMap.dataset.bookedSeats || '[]');
        const seatNumberInput = document.getElementById('seat_number');
        const selectedSeatDisplay = document.getElementById('selected-seat-display');
        
        for (let i = 1; i <= totalSeats; i++) {
            const seat = document.createElement('div');
            const seatNumber = `${String.fromCharCode(64 + Math.ceil(i / seatsPerRow))}${i % seatsPerRow || seatsPerRow}`;
            
            seat.classList.add('seat');
            seat.textContent = seatNumber;
            
            // Check if seat is already booked
            if (bookedSeats.includes(seatNumber)) {
                seat.classList.add('unavailable');
            } else {
                seat.addEventListener('click', function() {
                    // Remove selected class from all seats
                    document.querySelectorAll('.seat.selected').forEach(s => {
                        s.classList.remove('selected');
                    });
                    
                    // Add selected class to clicked seat
                    this.classList.add('selected');
                    
                    // Update form input value
                    seatNumberInput.value = seatNumber;
                    
                    // Update display
                    selectedSeatDisplay.textContent = seatNumber;
                });
            }
            
            seatMap.appendChild(seat);
        }
    }
    
    // Handle promotion code validation
    const validatePromoBtn = document.getElementById('validate-promo');
    const promoCodeInput = document.getElementById('promo_code');
    const promoMessage = document.getElementById('promo-message');
    const totalPrice = document.getElementById('total-price');
    
    if (validatePromoBtn && promoCodeInput && promoMessage && totalPrice) {
        validatePromoBtn.addEventListener('click', function() {
            const promoCode = promoCodeInput.value.trim();
            
            if (!promoCode) {
                promoMessage.innerHTML = '<div class="alert alert-warning">Please enter a promotion code.</div>';
                return;
            }
            
            // Send AJAX request to validate promo code
            fetch('/api/validate-promotion', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ promo_code: promoCode }),
            })
            .then(response => response.json())
            .then(data => {
                if (data.valid) {
                    const originalPrice = parseFloat(totalPrice.dataset.price);
                    const discountedPrice = originalPrice * (1 - (data.discount_percent / 100));
                    
                    promoMessage.innerHTML = `
                        <div class="alert alert-success">
                            <strong>Success!</strong> ${data.message}
                        </div>
                    `;
                    
                    // Update displayed price
                    totalPrice.textContent = `$${discountedPrice.toFixed(2)}`;
                } else {
                    promoMessage.innerHTML = `
                        <div class="alert alert-danger">
                            <strong>Invalid!</strong> ${data.message}
                        </div>
                    `;
                }
            })
            .catch(error => {
                console.error('Error:', error);
                promoMessage.innerHTML = '<div class="alert alert-danger">An error occurred. Please try again.</div>';
            });
        });
    }
});
