import React from "react";
import Button from 'react-bootstrap/Button';
import Form from "react-bootstrap/Form";
import InputGroup from "react-bootstrap/InputGroup";
import Row from "react-bootstrap/Row";
import Col from "react-bootstrap/Col";
import Spinner from 'react-bootstrap/Spinner';
import Card from 'react-bootstrap/Card';

function MBSSearchForm({ searchValues, setSearchValues, tradeConfigOptions, onSubmit, isPricing }) {
  const handleInputChange = (field) => (e) => {
    setSearchValues({ ...searchValues, [field]: e.target.value });
  };

  return (
    <Card className="shadow-sm" style={{ 
      borderRadius: '10px', 
      border: '1px solid #e2e8f0',
      marginBottom: '30px'
    }}>
      <Card.Header style={{ 
        backgroundColor: '#f7fafc', 
        borderBottom: '1px solid #e2e8f0',
        padding: '16px 20px'
      }}>
        <h5 style={{
          fontSize: '1.1rem',
          fontWeight: '600',
          color: '#2d3748',
          margin: 0
        }}>
          MBS Pricing Query
        </h5>
      </Card.Header>
      <Card.Body className="p-4">
        <Form onSubmit={onSubmit}>
          <Row className="align-items-end">
            <Col md={4}> 
              <Form.Group>
                <Form.Label 
                  className="text-secondary mb-2"
                  style={{ fontSize: '0.9rem', fontWeight: '500' }}
                >
                  CUSIP
                </Form.Label>
                <Form.Control 
                  required 
                  minLength="8" 
                  maxLength="9" 
                  name="cusip" 
                  id="cusip" 
                  value={searchValues.cusip} 
                  onChange={handleInputChange('cusip')}
                  style={{
                    borderRadius: '6px',
                    padding: '10px 12px',
                    border: '1px solid #e2e8f0',
                    fontSize: '0.95rem'
                  }}
                  className="shadow-sm"
                  placeholder="Enter CUSIP"
                />
              </Form.Group>
            </Col>
            <Col md={3}>
              <Form.Group>
                <Form.Label 
                  className="text-secondary mb-2"
                  style={{ fontSize: '0.9rem', fontWeight: '500' }}
                >
                  Trade Amount (thousands)
                </Form.Label>
                <InputGroup>    
                  <InputGroup.Text
                    style={{
                      backgroundColor: '#f8fafc',
                      border: '1px solid #e2e8f0',
                      borderRight: 'none'
                    }}
                  >
                    $ (k)
                  </InputGroup.Text>
                  <Form.Control 
                    placeholder="Dollar Amount" 
                    type="number" 
                    required 
                    min="5" 
                    max="10000" 
                    name="amount" 
                    value={searchValues.amount} 
                    onChange={handleInputChange('amount')}
                    style={{
                      borderRadius: '0 6px 6px 0',
                      padding: '10px 12px',
                      border: '1px solid #e2e8f0',
                      fontSize: '0.95rem'
                    }}
                    className="shadow-sm"
                  />
                </InputGroup>
              </Form.Group>
            </Col>
            {/* <Col md={3}>
              <Form.Group>
                <Form.Label 
                  className="text-secondary mb-2"
                  style={{ fontSize: '0.9rem', fontWeight: '500' }}
                >
                  Trade Configuration
                </Form.Label> 
                <Form.Select 
                  required 
                  name="tradeConfig" 
                  value={searchValues.tradeConfig} 
                  onChange={handleInputChange('tradeConfig')}
                  style={{
                    borderRadius: '6px',
                    padding: '10px 12px',
                    border: '1px solid #e2e8f0',
                    fontSize: '0.95rem'
                  }}
                  className="shadow-sm"
                >
                  {tradeConfigOptions.map((o) => (
                    <option key={o.key} value={o.key}>{o.text}</option>
                  ))}
                </Form.Select>
              </Form.Group>
            </Col> */}
            <Col md="auto" style={{ paddingBottom: '1px' }}>
              {isPricing ? (
                <Button 
                  disabled
                  style={{
                    padding: '10px 20px',
                    backgroundColor: '#3182ce',
                    border: 'none',
                    borderRadius: '6px'
                  }}
                >
                  <Spinner 
                    as="span" 
                    animation="border" 
                    size="sm" 
                    role="status" 
                    aria-hidden="true"
                    className="me-2"
                  /> 
                  Processing...
                </Button>
              ) : (
                <Button 
                  type="submit"
                  style={{
                    padding: '10px 20px',
                    backgroundColor: '#3182ce',
                    border: 'none',
                    borderRadius: '6px',
                    transition: 'all 0.2s ease'
                  }}
                  onMouseOver={(e) => e.target.style.backgroundColor = '#2c5282'}
                  onMouseOut={(e) => e.target.style.backgroundColor = '#3182ce'}
                >
                  Get Price
                </Button>
              )}
            </Col>
          </Row>
        </Form>
      </Card.Body>
    </Card>
  );
}

export default MBSSearchForm;