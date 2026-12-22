// Shared catalog, request tracking and current UI selections.
const WEEKDAYS_ORDERED = [
  { weekday: 5, day: "Saturday" },
  { weekday: 6, day: "Sunday" },
  { weekday: 0, day: "Monday" },
  { weekday: 1, day: "Tuesday" },
  { weekday: 2, day: "Wednesday" },
  { weekday: 3, day: "Thursday" },
  { weekday: 4, day: "Friday" },
];

const GOVERNORATES = [
  "Beheira", "Cairo", "Giza", "Alexandria", "Dakahlia", "Sharqia", "Qalyubia",
  "Gharbia", "Monufia", "Kafr El Sheikh", "Damietta", "Port Said", "Ismailia",
  "Suez", "Fayoum", "Beni Suef", "Minya", "Asyut", "Sohag", "Qena", "Luxor",
  "Aswan", "Red Sea", "New Valley", "Matrouh", "North Sinai", "South Sinai"
];

const BLOOD_TYPES = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-", "Unknown"];

let SPECIALTIES = [];
let DOCTORS = [];
const slotsRequestSeq = { booking: 0, reschedule: 0, recBook: 0 };
let reportRequestSeq = 0;
let detailRequestSeq = 0;

const state = {
  route: "landing",
  timeZone: "Africa/Cairo",
  publicSettings: null,
  theme: "light",
  chatbotSessionId: (() => { try { return localStorage.getItem("odh_chat_sid") || ""; } catch (e) { return ""; } })(),
};

// Keep the public catalog and display preferences when resetting an account.
const createSessionState = () => ({
  activeSection: "home",
  loading: { public: state.loading?.public ?? true, slots: false, portal: false, reports: false, detail: false },
  errors: { public: state.errors?.public ?? null, slots: null, portal: null, auth: null, reports: null, detail: null },
  patientTab: "dashboard",
  apptFilter: "upcoming",
  notifFilter: "all",
  selectedSpecialty: "all",
  searchQuery: "",
  selectedDoctorId: DOCTORS[0]?.id || "",
  selectedDate: getTodayIso(),
  selectedSlot: "",
  selectedSlotIso: "",
  availableSlots: [],
  rescheduleSlots: [],
  profilePhoto: "",
  bookingNotes: "",
  bookingVisitType: "new",
  rescheduleApptId: null,
  selectedApptId: null,
  selectedRecordId: null,
  sidebarOpen: false,
  loginRole: "patient",
  loginMethod: "email",
  loginIdentity: "",
  registerMethod: "email",
  loginEmail: null,
  loginPhone: null,
  loginOtpStep: "request",
  loginOtpMaskedPhone: "",
  loginOtpChannel: "",
  loginSms: null,
  tempReg: null,
  pendingBooking: null,
  chatbotOpen: false,
  chatbotExpanded: false,
  chatbotUseAI: false,
  chatbotLoading: false,
  chatbotMessages: [],
  chatbotSuggestions: [],
  contactSource: "contact",
  adminUserDefaultRole: "Patient",
  user: null,
  patientDashboard: null,
  appointments: [],
  records: [],
  notifications: [],
  settings: {
    smsReminders: true,
    emailUpdates: true,
    apptAlerts: true,
    language: "English"
  },
  resetEmail: "",
  resetCode: "",
  doctorTab: "dashboard",
  docApptFilter: "all",
  docApptSearch: "",
  docNotifFilter: "all",
  selectedDocApptId: null,
  editingScheduleDay: null,
  editingDocReport: false,
  doctorProfile: {
    id: "", rawId: null, name: "", rawName: "", specialty: "", title: "",
    experience: "", room: "", fee: 0, phone: "", email: "", bio: "", education: "", languages: ""
  },
  doctorSchedule: [],
  doctorAppointments: [],
  doctorNotifications: [],
  doctorSettings: { smsReminders: true, emailUpdates: true, queueAlerts: true, language: "English" },
  adminTab: "dashboard",
  adminUserRoleFilter: "all",
  adminUserSearch: "",
  selectedAdminUserId: null,
  adminApptFilter: "all",
  adminApptDoctorId: null,
  adminApptSearch: "",
  adminPayFilter: "all",
  adminPaySearch: "",
  adminReportTab: "departments",
  adminReportData: null,
  adminRoleTab: "doctor",
  adminNotifFilter: "all",
  adminDashboard: null,
  adminPaymentsSummary: null,
  rolePermissionsMeta: null,
  adminProfile: {
    id: "", rawId: null, name: "", title: "", email: "", phone: "", department: "", lastLogin: ""
  },
  adminUsers: [],
  adminDoctors: [],
  adminPayments: [],
  adminPermissions: {},
  adminNotifications: [],
  adminSystemSettings: {
    hospitalName: "Damanhour University Hospital",
    displayName: "One Day Hospital",
    supportEmail: "",
    supportPhone: "",
    workingHours: "Saturday – Thursday · 09:00 AM – 10:00 PM",
    currency: "EGP",
    notifyPatients: true,
    emailNotifications: true,
    smsNotifications: true
  },
  recTab: "dashboard",
  recApptFilter: "all",
  recApptSearch: "",
  selectedRecApptId: null,
  recPatientSearch: "",
  recDocSpecFilter: "all",
  recPayFilter: "all",
  recPaySearch: "",
  recNotifFilter: "all",
  recBookPatientId: "",
  recBookVisitType: "new",
  recBookNotes: "",
  recBookDoctorId: DOCTORS[0]?.id || "",
  recBookDate: getTodayIso(),
  recBookSlotIso: "",
  recBookSlots: [],
  recPatients: [],
  recScheduleOverview: [],
  recProfile: {
    id: "", rawId: null, name: "", title: "", email: "", phone: "", desk: "", shift: ""
  },
  recNotifications: [],
  recSettings: { deskAlerts: true, paymentSound: true, language: "English" }
});

Object.assign(state, createSessionState());
