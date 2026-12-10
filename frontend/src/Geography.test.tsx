import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it, vi } from 'vitest'
import { Geography } from './Geography'

const facilities = [
  { id: 'DEMO-A', name_ar: 'وحدة أ', governorate: 'الشمال', latitude: 29, longitude: 30, occupancy: 0 },
  { id: 'DEMO-B', name_ar: 'وحدة ب', governorate: null, region: 'الجنوب', latitude: null, longitude: null, occupancy: null },
]

it('offers equivalent list access without coordinates and filters every visible result', async () => {
  const user = userEvent.setup()
  const onSelect = vi.fn()
  render(<Geography facilities={facilities} selected="" onSelect={onSelect} onOpen={vi.fn()}/>)
  expect(screen.queryByRole('button', {name:'موقع DEMO-B'})).toBeNull()
  await user.selectOptions(screen.getByLabelText('المنطقة أو المحافظة'), 'الجنوب')
  expect(screen.queryByRole('button', {name:'اختيار DEMO-A'})).toBeNull()
  await user.click(screen.getByRole('button', {name:'اختيار DEMO-B'}))
  expect(onSelect).toHaveBeenCalledWith('DEMO-B')
})

it('supports keyboard marker selection, zoom and contextual facility navigation', async () => {
  const user = userEvent.setup()
  const onSelect = vi.fn()
  const onOpen = vi.fn()
  render(<Geography facilities={facilities} selected="DEMO-A" onSelect={onSelect} onOpen={onOpen}/>)
  screen.getByRole('button',{name:'موقع DEMO-A'}).focus()
  await user.keyboard('{Enter}')
  expect(onSelect).toHaveBeenCalledWith('DEMO-A')
  await user.click(screen.getByRole('button',{name:'تكبير الخريطة'}))
  expect(screen.getByRole('button',{name:'تصغير الخريطة'})).toBeEnabled()
  await user.click(screen.getByRole('button',{name:'فتح ملف المنشأة'}))
  expect(onOpen).toHaveBeenCalledWith('DEMO-A')
})
