/**
 * Purpose: Page-level React view for ManagementPage.
 */

import { useCallback, useEffect, useMemo, useState } from 'react'
import { ChevronDown, ChevronLeft, ChevronRight, Search, X } from 'lucide-react'
import { EmptyState, ErrorState, LoadingState } from '../components/Feedback'
import PersonCell from '../components/PersonCell'
import { apiPaths, recordsService } from '../services/attendance'
import { formatDate, formatDuration, formatTime } from '../services/format'
import api from '../services/api'

const initialForm = {
  employee_id: '',
  full_name: '',
  mobile_number: '',
  email: '',
  department: '',
  designation: '',
  username: '',
  password: '',
  confirm_password: '',
}

export default function ManagementPage({
  resource,
  canManage: hasManagementAccess,
  refreshKey,
  notify,
}) {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [filters, setFilters] = useState({
    date: '',
    status: '',
    employee: '',
  })
  const [pageNumber, setPageNumber] = useState(1)
  const [showForm, setShowForm] = useState(false)
  const [editing, setEditing] = useState(null)
  const [totalCount, setTotalCount] = useState(0)
  const [form, setForm] = useState(initialForm)
  const canManage = hasManagementAccess
    && resource === 'employees'

  const load = useCallback(async (silent = false) => {
    if (!silent) setLoading(true)
    setError('')
    try {
      const params = {
        search: search || undefined,
        page: pageNumber,
      }
      if (resource === 'attendance') {
        Object.assign(params, {
          date: filters.date || undefined,
          status: filters.status || undefined,
          employee: filters.employee || undefined,
        })
      }
      const { data } = await recordsService.list(apiPaths[resource], params)
      setItems(Array.isArray(data) ? data : data.results || [])
      setTotalCount(Array.isArray(data) ? data.length : data.count || 0)
    } catch (requestError) {
      setError(requestError.response?.data?.detail || requestError.message || 'API request failed')
    } finally {
      setLoading(false)
    }
  }, [filters, pageNumber, resource, search])

  useEffect(() => {
    const timeout = window.setTimeout(() => { void load() }, 0)
    return () => window.clearTimeout(timeout)
  }, [load, refreshKey])

  useEffect(() => {
    if (resource !== 'attendance') return undefined
    const interval = window.setInterval(() => { void load(true) }, 60000)
    return () => window.clearInterval(interval)
  }, [load, resource])

  async function saveRecord(event) {
    event.preventDefault()
    try {
      const payload = {
        employee_id: form.employee_id,
        full_name: form.full_name,
        mobile_number: form.mobile_number,
        email: form.email,
        department: form.department,
        designation: form.designation,
        username: form.username,
        password: form.password,
        confirm_password: form.confirm_password,
      }

      if (editing) {
        const changes = {
          full_name: payload.full_name,
          mobile_number: payload.mobile_number,
          email: payload.email,
          department: payload.department,
          designation: payload.designation,
        }
        await recordsService.update(apiPaths[resource], editing.id, changes)
      } else {
        await recordsService.create(apiPaths[resource], payload)
      }
      setShowForm(false)
      setEditing(null)
      setForm(initialForm)
      notify(editing ? 'Record updated successfully' : 'Record created successfully')
      void load()
    } catch (requestError) {
      const details = requestError.response?.data
      notify(
        typeof details === 'object' && details
          ? Object.values(details).flat().join(' ')
          : 'Could not save the record',
        'error',
      )
    }
  }

  async function openEmployeeForm() {
    setEditing(null)
    setForm({ ...initialForm, employee_id: 'EMP-001' })
    setShowForm(true)
    try {
      const { data } = await api.get('/employees/next-id/')
      setForm((current) => ({
        ...current,
        employee_id: data.employee_id || 'EMP-001',
      }))
    } catch (requestError) {
      notify(
        requestError.response?.data?.detail
          || 'Could not load the next employee ID.',
        'error',
      )
    }
  }

  function startEditing(item) {
    setEditing(item)
    setForm({
      employee_id: item.employee_id || '',
      full_name: item.full_name || '',
      mobile_number: item.mobile_number || '',
      email: item.email || '',
      department: item.department || '',
      designation: item.designation || '',
      username: '',
      password: '',
      confirm_password: '',
    })
    setShowForm(true)
  }

  async function toggleActive(item) {
    const active = !item.is_active
    try {
      await recordsService.update(apiPaths[resource], item.id, { is_active: active })
      notify(`Record ${active ? 'activated' : 'deactivated'}`)
      void load()
    } catch (requestError) {
      notify(requestError.response?.data?.detail || 'Could not update status', 'error')
    }
  }

  async function deleteRecord(item) {
    const name = item.full_name || 'this record'
    if (!window.confirm(`Delete ${name}? This cannot be undone.`)) return
    try {
      await recordsService.remove(apiPaths[resource], item.id)
      notify('Record deleted')
      void load()
    } catch (requestError) {
      notify(requestError.response?.data?.detail || 'Could not delete record', 'error')
    }
  }

  const columns = useMemo(() => ({
    employees: [
      { label: 'Employee', render: (item) => <PersonCell name={item.full_name} caption={item.employee_id} /> },
      { label: 'Department', key: 'department' },
      { label: 'Designation', key: 'designation' },
      { label: 'Mobile', key: 'mobile_number' },
      { label: 'Email', key: 'email' },
      { label: 'Status', render: (item) => <span className={`status-pill ${item.is_active ? 'present' : 'absent'}`}>{item.is_active ? 'Active' : 'Inactive'}</span> },
    ],
    attendance: [
      { label: 'Employee', render: (item) => <PersonCell name={item.employee_name} caption={item.employee_code} /> },
      { label: 'Date', render: (item) => formatDate(item.date) },
      { label: 'First login', render: (item) => formatTime(item.first_login) },
      { label: 'Last logout', render: (item) => formatTime(item.last_logout) },
      { label: 'Working time', render: (item) => formatDuration(item.total_working_seconds) },
      { label: 'Status', render: (item) => <span className={`status-pill ${item.status === 'PRESENT' ? 'present' : item.status === 'ABSENT' ? 'absent' : 'neutral'}`}>{item.status}</span> },
    ],
  }), [])

  return (
    <section className="panel table-panel">
      <div className="table-toolbar">
        <div className="management-toolbar-filters">
          <div className="search-box">
            <Search size={17} />
            <input
              aria-label={`Search ${resource}`}
              placeholder={`Search ${resource}…`}
              value={search}
              onChange={(event) => {
                setPageNumber(1)
                setSearch(event.target.value)
              }}
            />
          </div>
          {resource === 'attendance' && (
            <>
              <input
                aria-label="Filter by date"
                type="date"
                value={filters.date}
                onChange={(event) => {
                  setPageNumber(1)
                  setFilters({ ...filters, date: event.target.value })
                }}
              />
              <input
                aria-label="Filter by employee ID"
                placeholder="Employee ID"
                value={filters.employee}
                onChange={(event) => {
                  setPageNumber(1)
                  setFilters({ ...filters, employee: event.target.value })
                }}
              />
              <select
                aria-label="Filter by attendance status"
                value={filters.status}
                onChange={(event) => {
                  setPageNumber(1)
                  setFilters({ ...filters, status: event.target.value })
                }}
              >
                <option value="">All statuses</option>
                <option value="PRESENT">Present</option>
                <option value="ABSENT">Absent</option>
                <option value="INCOMPLETE">Incomplete</option>
              </select>
            </>
          )}
        </div>
        {canManage && (
          <button className="primary-button" onClick={openEmployeeForm}>
            Add employee <ChevronDown size={15} />
          </button>
        )}
      </div>
      {showForm && (
        <form className="create-form" onSubmit={saveRecord}>
          <div className="form-heading">
            <strong>{editing ? 'Edit' : 'Register'} employee</strong>
            <button type="button" className="icon-button" onClick={() => { setShowForm(false); setEditing(null) }} aria-label="Close form"><X size={17} /></button>
          </div>
          <label>Employee ID<input maxLength="20" readOnly={!editing} disabled={Boolean(editing)} placeholder="EMP-001" value={form.employee_id} onChange={(event) => setForm({ ...form, employee_id: event.target.value })} /></label>
          <label>Full name<input required maxLength="100" value={form.full_name} onChange={(event) => setForm({ ...form, full_name: event.target.value })} /></label>
          <label>Mobile number<input required type="tel" maxLength="20" value={form.mobile_number} onChange={(event) => setForm({ ...form, mobile_number: event.target.value })} /></label>
          <label>Email<input required type="email" value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} /></label>
          <label>Department<input required maxLength="100" value={form.department} onChange={(event) => setForm({ ...form, department: event.target.value })} /></label>
          <label>Designation<input maxLength="100" value={form.designation} onChange={(event) => setForm({ ...form, designation: event.target.value })} /></label>
          {!editing && (
            <>
              <label>Login username<input required maxLength="150" value={form.username} onChange={(event) => setForm({ ...form, username: event.target.value })} /></label>
              <label>Temporary password<input required type="password" autoComplete="new-password" value={form.password} onChange={(event) => setForm({ ...form, password: event.target.value })} /></label>
              <label>Confirm password<input required type="password" autoComplete="new-password" value={form.confirm_password} onChange={(event) => setForm({ ...form, confirm_password: event.target.value })} /></label>
            </>
          )}
          <button className="primary-button" type="submit">Save record</button>
        </form>
      )}
      {loading ? <LoadingState /> : error ? <ErrorState message={error} onRetry={load} /> : items.length ? (
        <>
          <div className="table-scroll">
            <table>
              <thead>
                <tr>{columns[resource].map((column) => <th key={column.label}>{column.label}</th>)}{canManage && <th>Actions</th>}</tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.id}>
                    {columns[resource].map((column) => <td key={column.label}>{column.render ? column.render(item) : item[column.key] || '—'}</td>)}
                    {canManage && <td><div className="row-actions">
                      <button className="edit-button" onClick={() => startEditing(item)}>Edit</button>
                      <button className="edit-button" onClick={() => toggleActive(item)}>{item.is_active ? 'Deactivate' : 'Activate'}</button>
                      <button className="delete-button" onClick={() => deleteRecord(item)}>Delete</button>
                    </div></td>}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="table-footer">
            <span>{items.length} of {totalCount} records</span>
            <div>
              <button className="page-button" disabled={pageNumber <= 1} onClick={() => setPageNumber((number) => number - 1)} aria-label="Previous page"><ChevronLeft size={17} /></button>
              <span>Page {pageNumber}</span>
              <button className="page-button" disabled={pageNumber >= Math.ceil(totalCount / 25)} onClick={() => setPageNumber((number) => number + 1)} aria-label="Next page"><ChevronRight size={17} /></button>
            </div>
          </div>
        </>
      ) : <EmptyState title={`No ${resource} found`} />}
    </section>
  )
}
