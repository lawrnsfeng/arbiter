// Consumer: the web front end shows a user's display name from the users service.
export async function displayName(baseUrl: string, id: number): Promise<string> {
  const res = await fetch(`${baseUrl}/users/${id}`, { headers: { Accept: "application/json" } });
  const user = (await res.json()) as { name: string };
  return user.name.toUpperCase(); // throws TypeError if `name` is missing
}
