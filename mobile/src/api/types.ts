// Friendly aliases over the generated OpenAPI types (src/api/schema.ts — regenerate with `npm run gen:api`).
import type { components } from './schema';

type S = components['schemas'];

export type CheckRequest = S['CheckRequest'];
export type Decision = S['Decision'];
export type Segment = S['Segment'];
export type NextAction = S['NextAction'];
export type MissingContext = S['MissingContext'];
export type ParkingStatus = S['ParkingStatus'];
export type PaymentStatus = S['PaymentStatus'];
export type SideOfSign = S['SideOfSign'];
export type PhotoUploaded = S['PhotoUploaded'];
export type FeedbackVerdict = S['FeedbackVerdict'];
