import React, { useState } from 'react';
import { Container, Form, Button, Card, Alert, Spinner } from 'react-bootstrap';
import { auth } from '../services/auth';

function Login({ onLoginSuccess }) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);

    try {
      await auth.signIn(email, password);
      if (onLoginSuccess) {
        onLoginSuccess();
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <Container className="d-flex justify-content-center align-items-center" style={{ minHeight: '70vh' }}>
      <Card style={{ 
        width: '400px', 
        borderRadius: '10px',
        boxShadow: '0 4px 12px rgba(0,0,0,0.08)'
      }}>
        <Card.Header 
          className="text-center py-3" 
          style={{ 
            backgroundColor: '#f7fafc',
            borderBottom: '1px solid #e2e8f0'
          }}
        >
          <h4 style={{ 
            margin: 0, 
            color: '#2d3748',
            fontWeight: '600'
          }}>
            ficc<span style={{ color: '#3182ce' }}>.ai</span> Login
          </h4>
        </Card.Header>
        <Card.Body className="px-4 py-4">
          {error && (
            <Alert variant="danger">{error}</Alert>
          )}
          <Form onSubmit={handleSubmit}>
            <Form.Group className="mb-3">
              <Form.Label style={{ 
                fontSize: '0.9rem',
                fontWeight: '500',
                color: '#4a5568'
              }}>
                Email Address
              </Form.Label>
              <Form.Control
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                placeholder="your@email.com"
                style={{
                  borderRadius: '6px',
                  padding: '10px 12px',
                  border: '1px solid #e2e8f0',
                  fontSize: '0.95rem'
                }}
                className="shadow-sm"
              />
            </Form.Group>
            <Form.Group className="mb-4">
              <Form.Label style={{ 
                fontSize: '0.9rem',
                fontWeight: '500',
                color: '#4a5568'
              }}>
                Password
              </Form.Label>
              <Form.Control
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                placeholder="••••••••"
                style={{
                  borderRadius: '6px',
                  padding: '10px 12px',
                  border: '1px solid #e2e8f0',
                  fontSize: '0.95rem'
                }}
                className="shadow-sm"
              />
            </Form.Group>
            <Button
              type="submit"
              disabled={loading}
              style={{
                width: '100%',
                padding: '10px',
                backgroundColor: '#3182ce',
                border: 'none',
                borderRadius: '6px',
                fontWeight: '500',
                transition: 'all 0.2s ease'
              }}
              onMouseOver={(e) => e.currentTarget.style.backgroundColor = '#2c5282'}
              onMouseOut={(e) => e.currentTarget.style.backgroundColor = '#3182ce'}
            >
              {loading ? (
                <>
                  <Spinner
                    as="span"
                    animation="border"
                    size="sm"
                    role="status"
                    aria-hidden="true"
                    className="me-2"
                  />
                  Signing in...
                </>
              ) : (
                'Sign In'
              )}
            </Button>
          </Form>
          <div className="mt-4 text-center">
            <small className="text-muted">
              Beta - contact ficc.ai to learn more
            </small>
          </div>
        </Card.Body>
      </Card>
    </Container>
  );
}

export default Login;