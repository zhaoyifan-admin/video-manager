export interface DashboardOverview {
  communityCount: number
  roomCount: number
  ownerCount: number
  receivableThisMonth: number
  collectedThisMonth: number
  collectionRate: number
  pendingRepairCount: number
  overdueBillCount: number
  equipmentAlertCount: number
  stage: string
}

export interface PageResult<T> {
  items: T[]
  total: number
  page: number
  pageSize: number
}

export interface OptionItem {
  value: number
  label: string
}

export interface DictOptionSet {
  code: string
  name: string
  items: Array<{ value: string; label: string }>
}

export interface DeptOption {
  id: number
  code: string
  name: string
  parentId: number
  children: DeptOption[]
}

export interface FormOptions {
  departments: DeptOption[]
  posts: Array<{ id: number; code: string; name: string }>
  roles: Array<{ code: string; name: string; builtIn: boolean }>
}

export interface CommunityItem {
  id: number
  communityCode: string
  communityName: string
  communityType: string
  province: string
  city: string
  district: string
  address: string
  deptId: number
  deptName?: string
  companyName: string
  contactName: string
  contactPhone: string
  status: boolean
  remark: string
  createdAt?: string
}

export interface BuildingItem {
  id: number
  communityId: number
  communityName?: string
  buildingCode: string
  buildingName: string
  buildingType: string
  floors: number
  unitCount: number
  completedAt: string | null
  status: boolean
  remark: string
}

export interface UnitItem {
  id: number
  communityId: number
  communityName?: string
  buildingId: number
  buildingName?: string
  unitCode: string
  unitName: string
  floors: number
  elevatorFlag: boolean
  stairCount: number
  status: boolean
  remark: string
}

export interface RoomItem {
  id: number
  communityId: number
  communityName?: string
  buildingId: number
  buildingName?: string
  unitId: number
  unitName?: string
  roomCode: string
  roomName: string
  floor: number
  roomType: string
  area: number
  orientation: string
  useStatus: string
  status: boolean
  remark: string
}

export interface OwnerItem {
  id: number
  communityId: number
  communityName?: string
  roomId: number
  roomName?: string
  buildingName?: string
  unitName?: string
  ownerName: string
  ownerType: string
  idType: string
  idNo: string
  phone: string
  gender: string
  relation: string
  isPrimary: boolean
  moveInDate: string | null
  status: boolean
  remark: string
}

export interface FeeItemItem {
  id: number
  communityId: number
  communityName?: string
  feeCode: string
  feeName: string
  feeType: string
  chargeMode: string
  unitPrice: number
  priceUnit: string
  areaBased: boolean
  status: boolean
  remark: string
}

export interface BillItem {
  id: number
  billNo: string
  communityId: number
  communityName?: string
  roomId: number
  roomName?: string
  ownerId: number
  ownerName?: string
  feeItemId: number
  feeName?: string
  billingPeriod: string
  chargeAmount: number
  discountAmount: number
  receivableAmount: number
  receivedAmount: number
  dueDate: string | null
  billStatus: string
  remark: string
}

export interface PaymentItem {
  id: number
  paymentNo: string
  billId: number
  billNo?: string
  communityId: number
  communityName?: string
  amount: number
  payMethod: string
  paidAt: string
  payee: string
  remark: string
}

export interface OverdueReport extends PageResult<BillItem> {
  receivable: number
  received: number
  outstanding: number
  collectionRate: number
  overdueCount: number
  totalCount: number
}
