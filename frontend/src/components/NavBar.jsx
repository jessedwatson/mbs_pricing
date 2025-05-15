import React from 'react';
import { Link } from 'react-router-dom';
import Container from 'react-bootstrap/Container';
import Nav from 'react-bootstrap/Nav';
import Navbar from 'react-bootstrap/Navbar';
import Button from 'react-bootstrap/Button';

function NavBar({ userEmail, isLoggedIn, onLogout }) {
  const currentDate = new Date();
  const formattedDate = currentDate.toLocaleDateString('en-US', {
    month: '2-digit',
    day: '2-digit',
    year: 'numeric'
  });
  
  const formattedTime = currentDate.toLocaleTimeString('en-US', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: true
  });

  return (
    <Navbar 
      bg='white' 
      expand='lg' 
      className="shadow-sm mb-4" 
      style={{ 
        borderBottom: '1px solid #eaeaea',
        padding: '0.75rem 1rem'
      }}
    >
      <Container fluid>
        <Navbar.Brand 
          as={Link} 
          to="/" 
          style={{ 
            fontWeight: '700',
            color: '#2c3e50',
            fontSize: '1.5rem',
            letterSpacing: '-0.01em'
          }}
        >
          ficc<span style={{ color: '#3182ce' }}>.ai</span>
        </Navbar.Brand>
        <Navbar.Toggle aria-controls='basic-navbar-nav' />
        <Navbar.Collapse id='basic-navbar-nav'>
          <Nav className='me-auto' style={{ marginLeft: '20px'}}>
            <Nav.Link 
              as={Link}
              to="/" 
              style={{ 
                marginLeft: '10px', 
                marginRight: '10px',
                padding: '8px 16px',
                borderRadius: '6px',
                transition: 'all 0.2s ease',
                color: '#4a5568',
                fontWeight: '500'
              }}
              className="hover-effect"
              onMouseOver={(e) => e.currentTarget.style.backgroundColor = '#f7fafc'}
              onMouseOut={(e) => e.currentTarget.style.backgroundColor = 'transparent'}
            >
              MBS Pricing Engine
            </Nav.Link>
            <Nav.Link 
              as={Link}
              to="/contact" 
              style={{ 
                marginLeft: '10px', 
                marginRight: '10px',
                padding: '8px 16px',
                borderRadius: '6px',
                transition: 'all 0.2s ease',
                color: '#4a5568',
                fontWeight: '500'
              }}
              className="hover-effect"
              onMouseOver={(e) => e.currentTarget.style.backgroundColor = '#f7fafc'}
              onMouseOut={(e) => e.currentTarget.style.backgroundColor = 'transparent'}
            >
              Contact
            </Nav.Link>
          </Nav>
          <div className="d-flex align-items-center">
            <span className="text-muted small" style={{ 
              marginRight: '15px', 
              padding: '6px 12px',
              border: '1px solid #e2e8f0',
              borderRadius: '6px',
              backgroundColor: '#f8fafc',
              fontSize: '0.85rem',
              color: '#64748b',
              fontWeight: '500'
            }}>
              Priced at {formattedDate}, {formattedTime}
            </span>
            
            {isLoggedIn ? (
              <div className="d-flex align-items-center">
                <div style={{
                  marginLeft: '10px',
                  padding: '6px 12px',
                  backgroundColor: '#f8fafc',
                  borderRadius: '6px',
                  border: '1px solid #e2e8f0',
                  fontSize: '0.9rem',
                  color: '#4a5568',
                  display: 'flex',
                  alignItems: 'center',
                  marginRight: '10px'
                }}>
                  <span style={{ marginRight: '5px' }}>Signed in as:</span>
                  <span style={{
                    color: '#3182ce',
                    fontWeight: '500'
                  }}>
                    {userEmail}
                  </span>
                </div>
                <Button 
                  variant="outline-secondary"
                  size="sm"
                  onClick={onLogout}
                  style={{
                    borderRadius: '6px',
                    padding: '6px 12px',
                    fontSize: '0.9rem'
                  }}
                >
                  Sign Out
                </Button>
              </div>
            ) : (
              <Button 
                as={Link}
                to="/login"
                style={{
                  padding: '8px 16px',
                  backgroundColor: '#3182ce',
                  border: 'none',
                  borderRadius: '6px',
                  transition: 'all 0.2s ease'
                }}
                onMouseOver={(e) => e.currentTarget.style.backgroundColor = '#2c5282'}
                onMouseOut={(e) => e.currentTarget.style.backgroundColor = '#3182ce'}
              >
                Sign In
              </Button>
            )}
          </div>
        </Navbar.Collapse>
      </Container>
    </Navbar>
  );
}

export default NavBar;