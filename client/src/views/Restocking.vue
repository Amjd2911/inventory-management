<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div v-if="error" class="error">{{ error }}</div>

    <div class="card budget-card">
      <div class="budget-row">
        <label for="budget" class="budget-label">{{ t('restocking.budget') }}</label>
        <span class="budget-value">{{ formatCurrency(budget, currentCurrency) }}</span>
      </div>
      <input
        id="budget"
        v-model.number="budget"
        type="range"
        min="0"
        :max="maxBudget"
        :step="budgetStep"
        class="budget-slider"
      />
      <div class="budget-hint">
        {{ t('restocking.budgetHint', { amount: formatCurrency(maxBudget, currentCurrency) }) }}
      </div>
    </div>

    <div class="stats-grid">
      <div class="stat-card info">
        <div class="stat-label">{{ t('restocking.allocated') }}</div>
        <div class="stat-value">{{ formatCurrency(result.total_cost, currentCurrency) }}</div>
      </div>
      <div class="stat-card success">
        <div class="stat-label">{{ t('restocking.remaining') }}</div>
        <div class="stat-value">{{ formatCurrency(result.remaining_budget, currentCurrency) }}</div>
      </div>
      <div class="stat-card warning">
        <div class="stat-label">{{ t('restocking.itemsSelected') }}</div>
        <div class="stat-value">{{ result.items.length }}</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">{{ t('restocking.maxLeadTime') }}</div>
        <div class="stat-value">{{ maxLeadTime ? t('orders.leadTimeDays', { days: maxLeadTime }) : '-' }}</div>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <h3 class="card-title">{{ t('restocking.recommendations') }}</h3>
        <button
          class="place-order-btn"
          :disabled="!result.items.length || placing"
          @click="placeOrder"
        >
          {{ placing ? t('restocking.placing') : t('restocking.placeOrder') }}
        </button>
      </div>

      <div v-if="confirmation" class="confirmation">{{ confirmation }}</div>

      <div v-if="!result.items.length" class="empty">{{ t('restocking.noRecommendations') }}</div>
      <div v-else class="table-container">
        <table>
          <thead>
            <tr>
              <th>{{ t('restocking.table.sku') }}</th>
              <th>{{ t('restocking.table.item') }}</th>
              <th>{{ t('restocking.table.trend') }}</th>
              <th class="num">{{ t('restocking.table.forecast') }}</th>
              <th class="num">{{ t('restocking.table.needed') }}</th>
              <th class="num">{{ t('restocking.table.quantity') }}</th>
              <th class="num">{{ t('restocking.table.unitCost') }}</th>
              <th class="num">{{ t('restocking.table.lineTotal') }}</th>
              <th class="num">{{ t('restocking.table.leadTime') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in result.items" :key="item.sku">
              <td><strong>{{ item.sku }}</strong></td>
              <td>{{ translateProductName(item.name) }}</td>
              <td><span :class="['badge', item.trend]">{{ t(`trends.${item.trend}`) }}</span></td>
              <td class="num">{{ item.forecasted_demand }}</td>
              <td class="num">{{ item.needed_quantity }}</td>
              <td class="num">
                <strong>{{ item.recommended_quantity }}</strong>
                <span v-if="item.recommended_quantity < item.needed_quantity" class="partial">
                  / {{ item.needed_quantity }}
                </span>
              </td>
              <td class="num">{{ formatCurrencyWithDecimals(item.unit_cost, currentCurrency, 2) }}</td>
              <td class="num">{{ formatCurrency(item.line_total, currentCurrency) }}</td>
              <td class="num">{{ t('orders.leadTimeDays', { days: item.lead_time_days }) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, watch, onMounted } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrency, formatCurrencyWithDecimals } from '../utils/currency'

export default {
  name: 'Restocking',
  setup() {
    const { t, currentCurrency, translateProductName } = useI18n()

    const budget = ref(0)
    const maxBudget = ref(0)
    const result = ref({ total_cost: 0, remaining_budget: 0, max_useful_budget: 0, items: [] })
    const error = ref(null)
    const placing = ref(false)
    const confirmation = ref('')

    // ~100 slider positions across the useful range, rounded to a clean $100 step.
    const budgetStep = computed(() => Math.max(100, Math.round(maxBudget.value / 100 / 100) * 100))

    const maxLeadTime = computed(() =>
      result.value.items.reduce((max, i) => Math.max(max, i.lead_time_days), 0)
    )

    const loadRecommendations = async () => {
      try {
        error.value = null
        result.value = await api.getRestockRecommendations(budget.value)
      } catch (err) {
        error.value = 'Failed to load recommendations: ' + err.message
      }
    }

    // Debounce slider drags so we don't fire a request per pixel.
    let debounceTimer = null
    watch(budget, () => {
      confirmation.value = ''
      clearTimeout(debounceTimer)
      debounceTimer = setTimeout(loadRecommendations, 150)
    })

    const placeOrder = async () => {
      placing.value = true
      try {
        const order = await api.createRestockOrder({
          budget: budget.value,
          items: result.value.items.map(i => ({ sku: i.sku, quantity: i.recommended_quantity }))
        })
        confirmation.value = t('restocking.orderPlaced', { number: order.order_number, days: order.lead_time_days })
      } catch (err) {
        error.value = t('restocking.orderFailed', { error: err.response?.data?.detail || err.message })
      } finally {
        placing.value = false
      }
    }

    onMounted(async () => {
      // A zero-budget call tells us how much it costs to cover every need: that is the slider max.
      await loadRecommendations()
      maxBudget.value = Math.ceil(result.value.max_useful_budget / 1000) * 1000
      budget.value = Math.round(maxBudget.value / 2 / 1000) * 1000
    })

    return {
      t,
      budget,
      maxBudget,
      budgetStep,
      result,
      maxLeadTime,
      error,
      placing,
      confirmation,
      placeOrder,
      currentCurrency,
      translateProductName,
      formatCurrency,
      formatCurrencyWithDecimals
    }
  }
}
</script>

<style scoped>
.budget-card {
  margin-bottom: 1.5rem;
}

.budget-row {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-bottom: 0.75rem;
}

.budget-label {
  font-weight: 600;
  color: #0f172a;
}

.budget-value {
  font-size: 1.75rem;
  font-weight: 700;
  color: #0f172a;
}

.budget-slider {
  width: 100%;
  accent-color: #3b82f6;
  cursor: pointer;
}

.budget-hint {
  margin-top: 0.5rem;
  font-size: 0.875rem;
  color: #64748b;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.place-order-btn {
  background: #0f172a;
  color: #fff;
  border: none;
  border-radius: 8px;
  padding: 0.625rem 1.25rem;
  font-weight: 600;
  cursor: pointer;
}

.place-order-btn:hover:not(:disabled) {
  background: #1e293b;
}

.place-order-btn:disabled {
  background: #cbd5e1;
  cursor: not-allowed;
}

.confirmation {
  background: #dcfce7;
  color: #166534;
  padding: 0.75rem 1rem;
  border-radius: 8px;
  margin-bottom: 1rem;
}

.empty {
  color: #64748b;
  padding: 1.5rem 0;
  text-align: center;
}

.num {
  text-align: right;
}

.partial {
  color: #64748b;
  font-size: 0.813rem;
}
</style>
