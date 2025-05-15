import React from 'react';
import Card from 'react-bootstrap/Card';
import Table from 'react-bootstrap/Table';

function MBSPricingResults({ 
  cusip,
  isPriceHidden,
  predictedPrice,
  referenceFeatures,
  maturityDate
}) {
  // Styling for the component
  const styles = {
    resultsContainer: {
      marginBottom: '32px'
    },
    card: {
      borderRadius: '10px',
      border: '1px solid #e2e8f0',
      boxShadow: '0 2px 5px rgba(0,0,0,0.05)',
    },
    cardHeader: {
      backgroundColor: '#f7fafc',
      padding: '16px 20px',
      borderBottom: '1px solid #e2e8f0'
    },
    headerTitle: {
      color: '#2d3748',
      fontSize: '1.1rem',
      fontWeight: '600',
      margin: 0
    },
    resultsTable: {
      marginBottom: 0
    },
    tableHeader: {
      backgroundColor: '#edf2f7',
      fontWeight: '600',
      color: '#4a5568',
      fontSize: '0.9rem',
      padding: '12px 16px'
    },
    tableCell: {
      padding: '12px 16px',
      borderBottom: '1px solid #e2e8f0'
    },
    highlightCell: {
      backgroundColor: '#ebf8ff',
      fontWeight: '600',
      color: '#2b6cb0',
      padding: '4px 10px',
      borderRadius: '4px',
      display: 'inline-block'
    },
    sectionTitle: {
      fontSize: '1rem',
      fontWeight: '600',
      color: '#2d3748',
      marginTop: '1.5rem',
      marginBottom: '1rem',
      paddingBottom: '0.5rem',
      borderBottom: '1px solid #f7fafc'
    },
    featuresTable: {
      borderRadius: '8px',
      overflow: 'hidden',
      marginBottom: '1.5rem'
    }
  };

  if (isPriceHidden) {
    return null;
  }

  return (
    <div style={styles.resultsContainer}>
      <Card style={styles.card}>
        <Card.Header style={styles.cardHeader}>
          <h5 style={styles.headerTitle}>Evaluation Results for {cusip}</h5>
        </Card.Header>
        <Card.Body className="pt-4 pb-4">
          <Table style={styles.resultsTable}>
            <thead>
              <tr>
                <th style={styles.tableHeader}>Evaluated Price (%)</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td style={styles.tableCell}>
                  <span style={styles.highlightCell}>{predictedPrice || "102.472"}</span>
                </td>
              </tr>
            </tbody>
          </Table>

          <h5 style={styles.sectionTitle}>Key reference features for {cusip}</h5>
          <Table bordered style={styles.featuresTable}>
            <thead>
              <tr>
                <th style={styles.tableHeader}>Agency</th>
                <th style={styles.tableHeader}>Program</th>
                <th style={styles.tableHeader}>Coupon</th>
                <th style={styles.tableHeader}>Maturity Date</th>
                <th style={styles.tableHeader}>WAM</th>
                <th style={styles.tableHeader}>WALA</th>
                <th style={styles.tableHeader}>Issue Date</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td style={styles.tableCell}>
                  {referenceFeatures?.agency || "FNMA"}
                </td>
                <td style={styles.tableCell}>
                  {referenceFeatures?.program || "CL"}
                </td>
                <td style={styles.tableCell}>
                  {referenceFeatures?.coupon || "4.500"}
                </td>
                <td style={styles.tableCell}>
                  {maturityDate || "04-01-2052"}
                </td>
                <td style={styles.tableCell}>
                  {referenceFeatures?.wam || "346.4"}
                </td>
                <td style={styles.tableCell}>
                  {referenceFeatures?.wala || "13.6"}
                </td>
                <td style={styles.tableCell}>
                  {referenceFeatures?.issueDate || "01-15-2022"}
                </td>
              </tr>
            </tbody>
          </Table>
        </Card.Body>
      </Card>
    </div>
  );
}

export default MBSPricingResults;