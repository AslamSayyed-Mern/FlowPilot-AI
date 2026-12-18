export interface User {
  id: string;
  email: string;
  full_name: string | null;
  is_active: boolean;
  timezone: string;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}
