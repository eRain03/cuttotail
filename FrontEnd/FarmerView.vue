<script setup>
import { reactive, ref, onMounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { API_BASE } from './utils_api_base'

const router = useRouter()

// 1. ????
const breeds = [
  "Aberdeen Angus", "Brahman", "Brangus", "Charol�s", "Fleckvieh", "Gir",
  "Girolando", "Guzer�", "Holand�s", "Illawarra", "Jersey", "Limousin",
  "Nelore", "Nelore Pintado", "Outros", "Pardo Su��o", "Red Angus",
  "Red Brahman", "Senepol", "Simental", "Sindi", "Tabapu�", "Wagyu"
]

// 2. 表单数据
const form = reactive({
  type: 'farmer',
  race: '',
  age: null,
  sex: 'Male (Bull)',
  quantity: null,
  state: '',
  city: '',
  contact: '',
  negotiable_date: '', // 旧字段：保持兼容 (废弃)
  // New fields for enhanced sale listing
  category: '',
  estimated_weight: null,
  weight_per_head: null, // ✅ 每头平均重量
  availability_start: '',
  availability_end: '',
  weight_type: 'live', // 'live' or 'dead'
  
  // ✅ 新增：@ (Arroba) 定价
  price_per_arroba: null, // 每 @ 价格
  total_arrobas: null, // 总 @ 数量（自动计算）
  
  // ✅ 新增：多媒体
  cattle_photos: [], // 多张照片（文件名数组）
  cattle_videos: [], // 视频（文件名数组）
  
  // ✅ 新增：详细地址和地图
  farm_address: '',
  google_maps_link: '',
  coordinates: null, // {lat, lng}
  use_manual_map: false, // 手动选择 vs 自动生成
  
  // ✅ 新增：屠宰场需求
  trucks_needed: null,
  cattle_per_truck: null,
  
  // ✅ 胴体出肉率
  yield_rate: 0.52, // 默认52%
  use_net_weight: false, // 是否使用净重
})

// 3. 文件数据
const files = reactive({
  photo: null, // 主照片（保持兼容）
  photos: [], // ✅ 多张照片
  videos: [], // ✅ 视频
  nfe: null,
  gta: null
})

const states = ref([])
const cities = ref([])
const loading = ref(false)
const loadingCities = ref(false)
const message = ref('')

// --- ?????????? (????) ---
onMounted(async () => {
  try {
    const res = await fetch('https://servicodados.ibge.gov.br/api/v1/localidades/estados')
    const data = await res.json()
    states.value = data.sort((a, b) => a.sigla.localeCompare(b.sigla))
  } catch (error) {
    console.error('API Error (States):', error)
  }
})

watch(() => form.state, async (newState) => {
  form.city = ''
  cities.value = []
  if (!newState) return

  loadingCities.value = true
  try {
    const res = await fetch(`https://servicodados.ibge.gov.br/api/v1/localidades/estados/${newState}/municipios`)
    const data = await res.json()
    cities.value = data.sort((a, b) => a.nome.localeCompare(b.nome))
  } catch (e) {
    console.error('API Error (Cities):', e)
  } finally {
    loadingCities.value = false
  }
})

// --- 4. 文件处理 ---
const handleFileUpload = (event, type) => {
  const file = event.target.files[0]
  if (file) {
    files[type] = file
  }
}

// ✅ 处理多文件上传
const handleMultipleFilesUpload = (event, type) => {
  const fileList = Array.from(event.target.files)
  files[type] = [...files[type], ...fileList]
}

// ✅ 自动计算总 @ 数
const calculateArrobas = () => {
  if (form.estimated_weight && form.estimated_weight > 0) {
    form.total_arrobas = (form.estimated_weight / 15).toFixed(2)
  }
}

// ✅ 监听重量变化，自动计算 @
watch(() => form.estimated_weight, calculateArrobas)

// ✅ 自动生成 Google Maps 链接
const generateGoogleMapsLink = () => {
  if (form.city && form.state && !form.use_manual_map) {
    const address = `${form.farm_address || form.city}, ${form.state}, Brazil`
    form.google_maps_link = `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(address)}`
  }
}

// ✅ 监听地址变化，自动生成地图链接
watch(() => [form.city, form.state, form.farm_address], generateGoogleMapsLink)

// --- 5. 提交表单 ---
const submitForm = async () => {
  const token = localStorage.getItem('token')
  if (!token) {
    if(confirm('Authentication required. Go to login?')) router.push('/login')
    return
  }
  
  if (!form.city || !form.race || !form.quantity) {
    alert('Please fill in all required fields.')
    return
  }

  loading.value = true
  message.value = ''
  
  try {
    // ✅ 文件上传辅助函数
    const uploadFile = async (fileObj) => {
      if (!fileObj) return null
      const fd = new FormData()
      fd.append('file', fileObj)
      const res = await fetch(`${API_BASE}/api/upload`, {
        method: 'POST',
        headers: { 'Authorization': `Bearer ${token}` },
        body: fd
      })
      if (!res.ok) throw new Error('File upload failed')
      const data = await res.json()
      return data.filename
    }

    // A. 上传主照片（兼容旧逻辑）
    const photoName = await uploadFile(files.photo)
    
    // ✅ B. 上传多张照片
    const photosNames = await Promise.all(
      files.photos.map(f => uploadFile(f))
    )
    
    // ✅ C. 上传视频
    const videosNames = await Promise.all(
      files.videos.map(f => uploadFile(f))
    )
    
    // D. 上传 NFe 和 GTA
    const [nfeName, gtaName] = await Promise.all([
      uploadFile(files.nfe),
      uploadFile(files.gta)
    ])

    // B. 构建提交数据
    const payload = {
      ...form,
      cattle_photo: photoName, // 主照片（兼容）
      cattle_photos: photosNames.filter(n => n), // ✅ 多张照片
      cattle_videos: videosNames.filter(n => n), // ✅ 视频
      nfe_file: nfeName,
      gta_file: gtaName,
      status: 'OPEN'
    }

    const response = await fetch(`${API_BASE}/api/farmer`, {
      method: 'POST',
      headers: { 
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`
      },
      body: JSON.stringify(payload)
    })
    
    if (response.status === 401) {
      localStorage.removeItem('token')
      router.push('/login')
      return
    }

    if (!response.ok) throw new Error('Submission failed')
    
    const result = await response.json()
    message.value = `✅ Success! Listing ID: ${result.id}`

    setTimeout(() => router.push('/'), 1500)
    
  } catch (e) {
    console.error(e)
    message.value = '❌ Error: ' + e.message
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="form-page">
    <a href="#" @click.prevent="router.push('/')" class="back-link">? Back to Home</a>
    
    <div class="form-container">
      <h2>Post Supply</h2>
      <p class="desc">Register your cattle for sale.</p>

      <form @submit.prevent="submitForm">
        
        <div class="form-group photo-upload">
          <label>?? Cattle Photo (Main Image)</label>
          <div class="file-input-wrapper">
            <input type="file" @change="handleFileUpload($event, 'photo')" accept="image/*" />
            <span class="file-tip" v-if="files.photo">Selected: {{ files.photo.name }}</span>
          </div>
        </div>

        <hr class="divider">

        <div class="row">
          <div class="form-group half">
            <label>State (UF)</label>
            <select v-model="form.state" required class="location-select">
              <option disabled value="">Select State</option>
              <option v-for="s in states" :key="s.id" :value="s.sigla">{{ s.sigla }}</option>
            </select>
          </div>
          <div class="form-group half">
            <label>City</label>
            <select v-model="form.city" :disabled="!form.state" required class="location-select">
              <option disabled value="">{{ loadingCities ? 'Loading...' : 'Select City' }}</option>
              <option v-for="c in cities" :key="c.id" :value="c.nome">{{ c.nome }}</option>
            </select>
          </div>
        </div>

        <div class="form-group">
          <label>Cattle Race</label>
          <select v-model="form.race" required>
            <option disabled value="">Select Race</option>
            <option v-for="b in breeds" :key="b" :value="b">{{ b }}</option>
          </select>
        </div>

        <div class="row">
          <div class="form-group half">
            <label>Age (Months)</label>
            <input type="number" v-model.number="form.age" placeholder="24" required />
          </div>
          <div class="form-group half">
            <label>Quantity</label>
            <input type="number" v-model.number="form.quantity" placeholder="50" required />
          </div>
        </div>

        <div class="row">
          <div class="form-group half">
            <label>Sex</label>
            <select v-model="form.sex" required>
              <option>Male (Bull)</option>
              <option>Female (Cow)</option>
              <option>Castrated (Steer)</option>
            </select>
          </div>
          <div class="form-group half">
            <label>Category</label>
            <select v-model="form.category">
              <option value="">Select Category</option>
              <option>Beef Cattle</option>
              <option>Dairy Cattle</option>
              <option>Dual Purpose</option>
            </select>
          </div>
        </div>

        <div class="row">
          <div class="form-group half">
            <label>Estimated Weight (kg)</label>
            <input type="number" v-model.number="form.estimated_weight" placeholder="Total estimated weight" step="0.01" @input="calculateArrobas" />
          </div>
          <div class="form-group half">
            <label>✅ Total @ (Arrobas) - Auto Calculated</label>
            <input type="number" v-model.number="form.total_arrobas" placeholder="Auto-calculated" step="0.01" readonly class="readonly-input" />
            <small class="hint">1 @ = 15kg</small>
          </div>
        </div>

        <div class="form-group">
          <label>✅ Price per @ (Arroba) - Optional</label>
          <input type="number" v-model.number="form.price_per_arroba" placeholder="e.g. 300.00" step="0.01" />
          <small class="hint">Recommended: Set your target price per @ for transparency</small>
        </div>

        <hr class="divider">

        <h3 style="margin-bottom: 15px;">📍 Farm Location & Address</h3>

        <div class="form-group">
          <label>Farm Address (Detailed)</label>
          <input type="text" v-model="form.farm_address" placeholder="Fazenda São João, Km 45 BR-163" />
        </div>

        <div class="form-group">
          <div style="display: flex; align-items: center; gap: 10px; margin-bottom: 10px;">
            <label style="margin: 0;">Google Maps Link</label>
            <button type="button" @click="form.use_manual_map = !form.use_manual_map" class="btn-toggle">
              {{ form.use_manual_map ? '✅ Manual' : '🤖 Auto' }}
            </button>
          </div>
          <input 
            type="url" 
            v-model="form.google_maps_link" 
            placeholder="https://maps.google.com/..." 
            :readonly="!form.use_manual_map"
            :class="{ 'readonly-input': !form.use_manual_map }"
          />
          <small class="hint">{{ form.use_manual_map ? 'Enter manually' : 'Auto-generated from address' }}</small>
        </div>

        <hr class="divider">

        <h3 style="margin-bottom: 15px;">📸 Media Upload (Photos & Videos)</h3>

        <div class="form-group photo-upload">
          <label>Main Cattle Photo</label>
          <div class="file-input-wrapper">
            <input type="file" @change="handleFileUpload($event, 'photo')" accept="image/*" />
            <span class="file-tip" v-if="files.photo">✅ Selected: {{ files.photo.name }}</span>
          </div>
        </div>

        <div class="form-group">
          <label>✅ Additional Photos (Multiple)</label>
          <input type="file" @change="handleMultipleFilesUpload($event, 'photos')" accept="image/*" multiple />
          <small class="hint">Selected: {{ files.photos.length }} file(s)</small>
        </div>

        <div class="form-group">
          <label>✅ Videos (Optional)</label>
          <input type="file" @change="handleMultipleFilesUpload($event, 'videos')" accept="video/*" multiple />
          <small class="hint">Selected: {{ files.videos.length }} file(s)</small>
        </div>

        <hr class="divider">

        <div class="row">
          <div class="form-group half">
            <label>Weight Type *</label>
            <select v-model="form.weight_type" required>
              <option value="live">Live Weight</option>
              <option value="dead">Dead Weight (Carcass)</option>
            </select>
            <small class="hint">Live: weighed at loading. Dead: weighed after slaughter by buyer.</small>
          </div>
          <div class="form-group half">
            <label>Availability Start</label>
            <input type="date" v-model="form.availability_start" />
          </div>
        </div>

        <div class="row">
          <div class="form-group half">
            <label>Availability End</label>
            <input type="date" v-model="form.availability_end" />
          </div>
          <div class="form-group half">
            <label>Contact Info</label>
            <input type="text" v-model="form.contact" placeholder="Email / Phone" required />
          </div>
        </div>

        <hr class="divider">

        <div class="file-section">
          <h3>Verification Docs (Optional)</h3>
          <p class="file-desc">Private documents for buyer verification.</p>

          <div class="form-group">
            <label>?? NF-e (Invoice)</label>
            <input type="file" @change="handleFileUpload($event, 'nfe')" accept=".pdf,image/*" />
          </div>

          <div class="form-group">
            <label>?? GTA (Animal Transit)</label>
            <input type="file" @change="handleFileUpload($event, 'gta')" accept=".pdf,image/*" />
          </div>
        </div>

        <button type="submit" :disabled="loading" class="btn-submit">
          {{ loading ? 'Uploading & Posting...' : 'Post Supply' }}
        </button>
      </form>

      <p v-if="message" class="success-msg">{{ message }}</p>
    </div>
  </div>
</template>

<style scoped>
.form-page { max-width: 600px; margin: 30px auto; padding: 0 20px 80px; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; }
.back-link { display: inline-block; margin-bottom: 20px; color: #666; text-decoration: none; font-size: 0.9rem; font-weight: 500; }
.form-container { background: white; padding: 30px; border-radius: 12px; box-shadow: 0 4px 20px rgba(0,0,0,0.05); border: 1px solid #eee; }
h2 { margin-top: 0; font-weight: 600; color: #2c3e50; }
.desc { color: #888; font-size: 0.9rem; margin-bottom: 25px; }
.divider { border: 0; border-top: 1px solid #f0f0f0; margin: 30px 0; }

.form-group { margin-bottom: 20px; }
.row { display: flex; gap: 15px; }
.half { flex: 1; }
label { display: block; margin-bottom: 8px; font-weight: 500; font-size: 0.85rem; color: #34495e; }
input[type="text"], input[type="number"], input[type="date"], select { width: 100%; padding: 12px; border: 1px solid #ddd; border-radius: 8px; font-size: 1rem; background: #fff; box-sizing: border-box; height: 48px; }
input:focus, select:focus { border-color: #2c3e50; outline: none; }

/* ???????? */
.photo-upload { background: #f8f9fa; padding: 20px; border-radius: 8px; border: 2px dashed #ddd; text-align: center; }
.file-input-wrapper { margin-top: 10px; }
.file-tip { display: block; margin-top: 8px; font-size: 0.8rem; color: #27ae60; font-weight: 600; }

.file-section h3 { font-size: 1rem; color: #2c3e50; margin-bottom: 5px; }
.file-desc { font-size: 0.8rem; color: #999; margin-bottom: 15px; }
input[type="file"] { font-size: 0.9rem; padding: 10px 0; width: 100%; }

.btn-submit { width: 100%; padding: 14px; background: #27ae60; color: white; border: none; border-radius: 8px; font-size: 1rem; cursor: pointer; margin-top: 10px; font-weight: 600; transition: background 0.2s; }
.btn-submit:hover { background: #219150; }
.btn-submit:disabled { background: #a5d6a7; cursor: not-allowed; }

.success-msg { margin-top: 20px; padding: 12px; background: #e8f5e9; color: #2e7d32; text-align: center; border-radius: 6px; font-weight: 500; }

/* ✅ 新增样式 */
.readonly-input {
  background: #f0f0f0;
  cursor: not-allowed;
}

.btn-toggle {
  padding: 6px 12px;
  background: #3498db;
  color: white;
  border: none;
  border-radius: 6px;
  font-size: 0.8rem;
  cursor: pointer;
  transition: background 0.2s;
}

.btn-toggle:hover {
  background: #2980b9;
}

.hint {
  display: block;
  margin-top: 4px;
  font-size: 0.8rem;
  color: #888;
}

@media (max-width: 600px) {
  .row { flex-direction: column; gap: 0; }
  .form-container { padding: 20px; }
}
</style>
