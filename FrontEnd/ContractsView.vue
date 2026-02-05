<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { API_BASE } from './utils_api_base'

const router = useRouter()

const contracts = ref([])
const loading = ref(false)
const showContractModal = ref(false)
const selectedContract = ref(null)
const signing = ref(false)
const signatureCode = ref('')

// 加载我的合同
const loadContracts = async () => {
  loading.value = true
  const token = localStorage.getItem('token')
  
  try {
    const res = await fetch(`${API_BASE}/api/my-contracts`, {
      headers: { 'Authorization': `Bearer ${token}` }
    })
    
    if (!res.ok) throw new Error('Failed to load contracts')
    
    const data = await res.json()
    contracts.value = data.contracts
  } catch (e) {
    console.error(e)
    alert('Failed to load contracts')
  } finally {
    loading.value = false
  }
}

// 查看合同详情
const viewContract = async (contract) => {
  const token = localStorage.getItem('token')
  try {
    const res = await fetch(`${API_BASE}/api/contracts/${contract.id}`, {
      headers: { 'Authorization': `Bearer ${token}` }
    })
    
    if (!res.ok) throw new Error('Failed to load contract details')
    
    const data = await res.json()
    selectedContract.value = data.contract
    showContractModal.value = true
  } catch (e) {
    console.error(e)
    alert('Failed to load contract details')
  }
}

// 签署合同
const signContract = async () => {
  if (!signatureCode.value) {
    alert('Please enter your signature confirmation code')
    return
  }
  
  signing.value = true
  const token = localStorage.getItem('token')
  const username = localStorage.getItem('username')
  
  try {
    const res = await fetch(`${API_BASE}/api/contracts/${selectedContract.value.id}/sign`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`
      },
      body: JSON.stringify({
        contract_id: selectedContract.value.id,
        signature_data: `SIGNED_BY_${username}_CODE_${signatureCode.value}`,
        signer_role: username === selectedContract.value.seller_id ? 'seller' : 'buyer'
      })
    })
    
    if (!res.ok) {
      const err = await res.json()
      throw new Error(err.detail || 'Signature failed')
    }
    
    const data = await res.json()
    alert(`✅ ${data.message}\nStatus: ${data.status}`)
    showContractModal.value = false
    signatureCode.value = ''
    loadContracts()
  } catch (e) {
    console.error(e)
    alert('Signature failed: ' + e.message)
  } finally {
    signing.value = false
  }
}

onMounted(loadContracts)

// 辅助函数
const getStatusBadgeClass = (status) => {
  const classes = {
    'draft': 'status-draft',
    'awaiting_signatures': 'status-pending',
    'partial_signed': 'status-partial',
    'fully_signed': 'status-success',
    'cancelled': 'status-cancelled'
  }
  return classes[status] || 'status-draft'
}

const getStatusText = (status) => {
  const texts = {
    'draft': 'Draft',
    'awaiting_signatures': 'Awaiting Signatures',
    'partial_signed': 'Partially Signed',
    'fully_signed': 'Fully Signed',
    'cancelled': 'Cancelled'
  }
  return texts[status] || status
}

const canSign = (contract) => {
  const username = localStorage.getItem('username')
  if (username === contract.seller_id && !contract.seller_signed) return true
  if (username === contract.buyer_id && !contract.buyer_signed) return true
  return false
}
</script>

<template>
  <div class="contracts-page">
    <div class="header">
      <button @click="router.push('/')" class="btn-back">← Back</button>
      <h1>📄 My Contracts</h1>
    </div>

    <div v-if="loading" class="loading">Loading contracts...</div>

    <div v-else-if="contracts.length === 0" class="empty-state">
      <span class="empty-icon">📝</span>
      <p>No contracts yet</p>
      <p class="hint">Contracts will appear here after proposals are accepted</p>
    </div>

    <div v-else class="contracts-grid">
      <div v-for="contract in contracts" :key="contract.id" class="contract-card" @click="viewContract(contract)">
        <div class="card-header">
          <span class="contract-id">Contract #{{ contract.id.slice(0, 8) }}</span>
          <span class="status-badge" :class="getStatusBadgeClass(contract.status)">
            {{ getStatusText(contract.status) }}
          </span>
        </div>

        <div class="card-body">
          <div class="info-row">
            <span class="label">Amount:</span>
            <span class="value">R$ {{ contract.total_amount.toLocaleString() }}</span>
          </div>
          <div class="info-row">
            <span class="label">Deposit:</span>
            <span class="value">R$ {{ contract.deposit_amount.toLocaleString() }}</span>
          </div>
          <div class="info-row">
            <span class="label">Created:</span>
            <span class="value">{{ new Date(contract.created_at * 1000).toLocaleDateString() }}</span>
          </div>
        </div>

        <div class="card-footer">
          <span v-if="contract.seller_signed" class="sign-indicator">✅ Seller Signed</span>
          <span v-else class="sign-indicator pending">⏳ Seller Pending</span>
          
          <span v-if="contract.buyer_signed" class="sign-indicator">✅ Buyer Signed</span>
          <span v-else class="sign-indicator pending">⏳ Buyer Pending</span>
        </div>
      </div>
    </div>

    <!-- Contract Detail Modal -->
    <div v-if="showContractModal && selectedContract" class="modal-overlay" @click="showContractModal = false">
      <div class="modal-card" @click.stop>
        <div class="modal-header">
          <h2>Contract Details</h2>
          <button class="btn-close" @click="showContractModal = false">×</button>
        </div>

        <div class="modal-body">
          <div class="contract-text">
            <pre>{{ selectedContract.contract_text }}</pre>
          </div>

          <div v-if="canSign(selectedContract)" class="signature-section">
            <h3>Sign Contract</h3>
            <p class="hint">Enter a confirmation code to sign this contract:</p>
            <input 
              v-model="signatureCode" 
              type="text" 
              placeholder="Enter confirmation code (e.g. your name or ID)"
              class="signature-input"
            />
            <button 
              @click="signContract" 
              :disabled="signing || !signatureCode" 
              class="btn-sign"
            >
              {{ signing ? 'Signing...' : '✍️ Sign Contract' }}
            </button>
          </div>

          <div v-else class="signature-status">
            <p v-if="selectedContract.status === 'fully_signed'" class="success">
              ✅ This contract has been fully signed by both parties
            </p>
            <p v-else class="info">
              ℹ️ You have already signed this contract. Waiting for counterparty.
            </p>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.contracts-page {
  max-width: 1200px;
  margin: 0 auto;
  padding: 40px 20px;
  font-family: 'Helvetica Neue', sans-serif;
}

.header {
  display: flex;
  align-items: center;
  gap: 20px;
  margin-bottom: 30px;
}

.btn-back {
  padding: 10px 20px;
  background: #ecf0f1;
  border: none;
  border-radius: 6px;
  cursor: pointer;
  font-weight: 600;
}

.btn-back:hover {
  background: #d5dbdb;
}

h1 {
  margin: 0;
  color: #2c3e50;
}

.loading, .empty-state {
  text-align: center;
  padding: 60px 20px;
  color: #888;
}

.empty-icon {
  font-size: 4rem;
  display: block;
  margin-bottom: 20px;
  opacity: 0.5;
}

.hint {
  font-size: 0.9rem;
  color: #aaa;
}

.contracts-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(350px, 1fr));
  gap: 20px;
}

.contract-card {
  background: white;
  border: 1px solid #e8e8e8;
  border-radius: 12px;
  padding: 20px;
  cursor: pointer;
  transition: all 0.3s ease;
}

.contract-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.08);
  border-color: #3498db;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 15px;
  padding-bottom: 10px;
  border-bottom: 1px solid #f0f0f0;
}

.contract-id {
  font-family: 'Courier New', monospace;
  font-size: 0.85rem;
  color: #7f8c8d;
  font-weight: 600;
}

.status-badge {
  padding: 4px 12px;
  border-radius: 20px;
  font-size: 0.75rem;
  font-weight: 700;
  text-transform: uppercase;
}

.status-draft {
  background: #ecf0f1;
  color: #7f8c8d;
}

.status-pending {
  background: #fff3cd;
  color: #856404;
}

.status-partial {
  background: #d1ecf1;
  color: #0c5460;
}

.status-success {
  background: #d4edda;
  color: #155724;
}

.status-cancelled {
  background: #f8d7da;
  color: #721c24;
}

.card-body {
  margin-bottom: 15px;
}

.info-row {
  display: flex;
  justify-content: space-between;
  padding: 8px 0;
  border-bottom: 1px dashed #f0f0f0;
}

.info-row:last-child {
  border-bottom: none;
}

.info-row .label {
  font-size: 0.85rem;
  color: #95a5a6;
}

.info-row .value {
  font-weight: 600;
  color: #2c3e50;
}

.card-footer {
  display: flex;
  justify-content: space-between;
  gap: 10px;
}

.sign-indicator {
  flex: 1;
  padding: 6px;
  background: #d4edda;
  color: #155724;
  border-radius: 4px;
  font-size: 0.75rem;
  text-align: center;
  font-weight: 600;
}

.sign-indicator.pending {
  background: #fff3cd;
  color: #856404;
}

/* Modal */
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background: rgba(0, 0, 0, 0.7);
  display: flex;
  justify-content: center;
  align-items: center;
  z-index: 1000;
  padding: 20px;
}

.modal-card {
  background: white;
  width: 100%;
  max-width: 900px;
  max-height: 90vh;
  border-radius: 12px;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.modal-header {
  padding: 20px;
  border-bottom: 1px solid #eee;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.modal-header h2 {
  margin: 0;
  font-size: 1.3rem;
  color: #2c3e50;
}

.btn-close {
  background: none;
  border: none;
  font-size: 2rem;
  color: #aaa;
  cursor: pointer;
  line-height: 1;
}

.btn-close:hover {
  color: #333;
}

.modal-body {
  padding: 30px;
  overflow-y: auto;
  flex: 1;
}

.contract-text {
  background: #f8f9fa;
  padding: 20px;
  border-radius: 8px;
  margin-bottom: 30px;
  border: 1px solid #dee2e6;
  max-height: 400px;
  overflow-y: auto;
}

.contract-text pre {
  white-space: pre-wrap;
  word-wrap: break-word;
  font-family: 'Courier New', monospace;
  font-size: 0.85rem;
  line-height: 1.6;
  color: #333;
  margin: 0;
}

.signature-section {
  background: #fff3e0;
  padding: 20px;
  border-radius: 8px;
  border: 2px solid #ffb74d;
}

.signature-section h3 {
  margin-top: 0;
  color: #e65100;
}

.signature-input {
  width: 100%;
  padding: 12px;
  border: 2px solid #ffb74d;
  border-radius: 6px;
  font-size: 1rem;
  margin-bottom: 15px;
  box-sizing: border-box;
}

.btn-sign {
  width: 100%;
  padding: 14px;
  background: #ff9800;
  color: white;
  border: none;
  border-radius: 6px;
  font-size: 1rem;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.2s;
}

.btn-sign:hover:not(:disabled) {
  background: #f57c00;
}

.btn-sign:disabled {
  background: #ccc;
  cursor: not-allowed;
}

.signature-status {
  padding: 20px;
  border-radius: 8px;
  text-align: center;
}

.signature-status .success {
  color: #155724;
  background: #d4edda;
  padding: 15px;
  border-radius: 6px;
}

.signature-status .info {
  color: #004085;
  background: #cce5ff;
  padding: 15px;
  border-radius: 6px;
}

@media (max-width: 768px) {
  .contracts-grid {
    grid-template-columns: 1fr;
  }
  
  .modal-card {
    max-width: 95vw;
  }
}
</style>
