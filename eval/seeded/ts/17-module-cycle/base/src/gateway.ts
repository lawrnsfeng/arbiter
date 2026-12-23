export interface Gateway {
  capture(ref: string, cents: number): boolean;
}
